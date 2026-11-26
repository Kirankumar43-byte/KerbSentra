from __future__ import annotations

import base64
import binascii
import contextlib
import hashlib
import uuid
from pathlib import Path
from typing import Any, cast

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authorization import (
    NOT_FOUND,
    authorize_object,
    record_authorization_audit,
)
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.time import utc_now
from app.models import Evidence, EvidenceCustody, NormalizedEvent, RawEvent
from app.schemas.evidence import (
    EvidenceCustodyAction,
    EvidenceCustodyResponse,
    EvidenceCustodyView,
    EvidenceDownloadView,
    EvidenceListResponse,
    EvidenceSourceType,
    EvidenceUploadRequest,
    EvidenceVerifyView,
    EvidenceView,
)
from app.schemas.ingestion import DataClass
from app.services.audit import write_audit
from app.services.incidents import get_incident_row
from app.services.normalization import canonical_json_bytes

settings = get_settings()

LIMITATIONS = [
    "Evidence bytes are stored outside the web root and are never served as static files.",
    "SHA-256 hashes establish integrity of stored bytes at verification time, not provenance.",
    "Evidence collection does not access live endpoints or external systems.",
]
_DOWNLOAD_LIMITATION = "Downloads are bounded to the configured evidence size limit."


def _evidence_view(row: Evidence) -> EvidenceView:
    return EvidenceView(
        id=row.id,
        incident_id=row.incident_id,
        normalized_event_id=row.normalized_event_id,
        sha256=row.sha256,
        source_type=cast(EvidenceSourceType, row.source_type),
        source_identifier=row.source_identifier,
        collected_at=row.collected_at,
        collected_by=row.collected_by,
        mime_type=row.mime_type,
        byte_size=row.byte_size,
        original_filename=row.original_filename,
        data_class=cast(DataClass, row.data_class),
    )


async def get_evidence_row(session: AsyncSession, evidence_id: uuid.UUID) -> Evidence:
    evidence = await session.get(Evidence, evidence_id)
    if evidence is None:
        raise AppError(404, "evidence_not_found", "evidence not found")
    return evidence


async def _custody(
    session: AsyncSession,
    *,
    evidence_id: uuid.UUID,
    action: EvidenceCustodyAction,
    actor_id: uuid.UUID,
    detail: dict[str, object],
    sha256: str | None = None,
    matched: bool | None = None,
) -> None:
    session.add(
        EvidenceCustody(
            evidence_id=evidence_id,
            action=action,
            actor_user_id=actor_id,
            detail=detail,
            sha256=sha256,
            matched=matched,
        )
    )


async def list_incident_evidence(
    session: AsyncSession, incident_id: uuid.UUID
) -> EvidenceListResponse:
    await get_incident_row(session, incident_id)
    result = await session.execute(
        select(Evidence)
        .where(Evidence.incident_id == incident_id)
        .order_by(Evidence.collected_at, Evidence.id)
    )
    return EvidenceListResponse(
        items=[_evidence_view(row) for row in result.scalars().all()],
        limitations=list(LIMITATIONS),
    )


async def collect_event_evidence(
    session: AsyncSession,
    *,
    incident_id: uuid.UUID,
    normalized_event_id: uuid.UUID,
    actor_id: uuid.UUID,
    actor_ip: str | None,
) -> EvidenceView:
    incident = await get_incident_row(session, incident_id)
    event = await session.get(NormalizedEvent, normalized_event_id)
    if event is None:
        raise AppError(404, "evidence.event_not_found", "normalized event not found")
    raw = await session.get(RawEvent, event.raw_event_id)
    if raw is None:
        raise AppError(404, "evidence.event_not_found", "raw event not found")
    existing = await session.execute(
        select(Evidence).where(
            Evidence.incident_id == incident.id,
            Evidence.normalized_event_id == normalized_event_id,
        )
    )
    if existing.scalars().first() is not None:
        raise AppError(409, "evidence.already_collected", "evidence already collected")
    evidence = Evidence(
        incident_id=incident.id,
        normalized_event_id=normalized_event_id,
        sha256=raw.payload_sha256,
        source_type="event",
        source_identifier=str(normalized_event_id),
        storage_ref=f"event:{normalized_event_id}",
        data_class=cast(DataClass, event.data_class),
        mime_type="application/json",
        byte_size=len(canonical_json_bytes(raw.payload)),
        original_filename=None,
        collected_by=actor_id,
    )
    session.add(evidence)
    await session.flush()
    await _custody(
        session,
        evidence_id=evidence.id,
        action="collected",
        actor_id=actor_id,
        detail={"source_type": "event", "normalized_event_id": str(normalized_event_id)},
        sha256=evidence.sha256,
    )
    await write_audit(
        session,
        action="evidence.collected",
        actor_user_id=actor_id,
        target_type="evidence",
        target_id=evidence.id,
        source_ip=actor_ip,
        context={
            "incident_id": str(incident.id),
            "source_type": "event",
            "sha256": evidence.sha256,
        },
    )
    view = _evidence_view(evidence)
    await session.commit()
    return view


def _max_base64_length() -> int:
    return 4 * ((settings.evidence_max_upload_bytes + 2) // 3)


def _valid_filename(filename: str) -> bool:
    if not filename or filename in {".", ".."}:
        return False
    if "/" in filename or "\\" in filename or "\x00" in filename:
        return False
    path = Path(filename)
    return path.name == filename and not path.is_absolute() and not path.drive


def _validate_upload(filename: str, mime_type: str, size: int) -> None:
    if not _valid_filename(filename):
        raise AppError(400, "evidence.invalid_filename", "filename is not valid")
    allowed_mimes = set(settings.evidence_allowed_mime_type_list)
    allowed_extensions = set(settings.evidence_allowed_extension_list)
    suffix = Path(filename).suffix.lower()
    if suffix not in allowed_extensions:
        raise AppError(400, "evidence.invalid_file_type", "file extension is not allowed")
    if mime_type.lower() not in allowed_mimes:
        raise AppError(400, "evidence.invalid_file_type", "MIME type is not allowed")
    if size > settings.evidence_max_upload_bytes:
        raise AppError(413, "evidence.too_large", "uploaded evidence exceeds the size limit")


def _decode_content(content_base64: str) -> bytes:
    if len(content_base64) > _max_base64_length():
        raise AppError(413, "evidence.too_large", "uploaded evidence exceeds the size limit")
    try:
        return base64.b64decode(content_base64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise AppError(400, "evidence.invalid_content", "content_base64 is not valid") from exc


def _safe_storage_ref(identifier: uuid.UUID, suffix: str) -> str:
    return f"{identifier}{suffix}"


def _storage_path(storage_ref: str) -> Path:
    path = settings.evidence_storage_path / storage_ref
    if path.name != storage_ref or ".." in Path(storage_ref).parts:
        raise AppError(400, "evidence.invalid_storage_ref", "storage reference is not valid")
    return path


async def upload_evidence(
    session: AsyncSession,
    *,
    incident_id: uuid.UUID,
    payload: EvidenceUploadRequest,
    actor_id: uuid.UUID,
    actor_ip: str | None,
) -> EvidenceView:
    incident = await get_incident_row(session, incident_id)
    content = _decode_content(payload.content_base64)
    _validate_upload(payload.filename, payload.mime_type, len(content))
    identifier = uuid.uuid4()
    suffix = Path(payload.filename).suffix.lower()
    storage_ref = _safe_storage_ref(identifier, suffix)
    path = _storage_path(storage_ref)
    digest = hashlib.sha256(content).hexdigest()
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        path.write_bytes(content)
    except OSError as exc:
        raise AppError(
            503, "evidence.storage_unavailable", "evidence storage is unavailable"
        ) from exc
    try:
        evidence = Evidence(
            id=identifier,
            incident_id=incident.id,
            sha256=digest,
            source_type="upload",
            source_identifier=payload.filename,
            storage_ref=storage_ref,
            data_class=payload.data_class,
            mime_type=payload.mime_type.lower(),
            byte_size=len(content),
            original_filename=payload.filename,
            collected_by=actor_id,
        )
        session.add(evidence)
        await session.flush()
        await _custody(
            session,
            evidence_id=evidence.id,
            action="collected",
            actor_id=actor_id,
            detail={
                "source_type": "upload",
                "filename": payload.filename,
                "note": payload.note,
                "mime_type": payload.mime_type.lower(),
            },
            sha256=digest,
        )
        await write_audit(
            session,
            action="evidence.collected",
            actor_user_id=actor_id,
            target_type="evidence",
            target_id=evidence.id,
            source_ip=actor_ip,
            context={
                "incident_id": str(incident.id),
                "source_type": "upload",
                "sha256": digest,
                "byte_size": len(content),
            },
        )
        view = _evidence_view(evidence)
        await session.commit()
    except Exception:
        with contextlib.suppress(Exception):
            await session.rollback()
        with contextlib.suppress(OSError):
            path.unlink(missing_ok=True)
        raise
    return view


async def upload_raw_evidence(
    session: AsyncSession,
    *,
    incident_id: uuid.UUID,
    content: bytes,
    filename: str,
    mime_type: str,
    data_class: DataClass,
    note: str | None,
    actor_id: uuid.UUID,
    actor_ip: str | None,
) -> EvidenceView:
    payload = EvidenceUploadRequest(
        content_base64=base64.b64encode(content).decode("ascii"),
        filename=filename,
        mime_type=mime_type,
        data_class=data_class,
        note=note,
    )
    return await upload_evidence(
        session,
        incident_id=incident_id,
        payload=payload,
        actor_id=actor_id,
        actor_ip=actor_ip,
    )


async def get_evidence(session: AsyncSession, evidence_id: uuid.UUID) -> EvidenceView:
    return _evidence_view(await get_evidence_row(session, evidence_id))


async def evidence_custody(
    session: AsyncSession, evidence_id: uuid.UUID
) -> EvidenceCustodyResponse:
    await get_evidence_row(session, evidence_id)
    result = await session.execute(
        select(EvidenceCustody)
        .where(EvidenceCustody.evidence_id == evidence_id)
        .order_by(EvidenceCustody.custodied_at, EvidenceCustody.id)
    )
    items = [
        EvidenceCustodyView(
            id=row.id,
            evidence_id=row.evidence_id,
            action=cast(EvidenceCustodyAction, row.action),
            actor_user_id=row.actor_user_id,
            at=row.custodied_at,
            sha256=row.sha256,
            matched=row.matched,
            detail=row.detail,
        )
        for row in result.scalars().all()
    ]
    return EvidenceCustodyResponse(evidence_id=evidence_id, items=items)


async def _evidence_bytes(session: AsyncSession, row: Evidence) -> bytes:
    limit = settings.evidence_max_upload_bytes
    if row.source_type == "event" and row.normalized_event_id is not None:
        payload = await _get_event_payload(session, row.normalized_event_id)
        content = canonical_json_bytes(payload)
        if len(content) > limit:
            raise AppError(413, "evidence.too_large", "evidence exceeds the configured size limit")
        return content
    path = _storage_path(row.storage_ref)
    try:
        if not path.is_file():
            raise AppError(404, NOT_FOUND, "stored evidence file was not found")
        if path.stat().st_size > limit:
            raise AppError(413, "evidence.too_large", "evidence exceeds the configured size limit")
        with path.open("rb") as handle:
            content = handle.read(limit + 1)
    except OSError as exc:
        raise AppError(
            503, "evidence.storage_unavailable", "evidence storage is unavailable"
        ) from exc
    if len(content) > limit:
        raise AppError(413, "evidence.too_large", "evidence exceeds the configured size limit")
    return content


async def _get_event_payload(
    session: AsyncSession, normalized_event_id: uuid.UUID
) -> dict[str, object]:
    result = await session.execute(
        select(RawEvent.payload)
        .join(NormalizedEvent, NormalizedEvent.raw_event_id == RawEvent.id)
        .where(NormalizedEvent.id == normalized_event_id)
    )
    payload = result.scalar_one_or_none()
    if payload is None:
        raise AppError(404, "evidence.event_not_found", "raw event not found")
    return payload


async def verify_evidence(
    session: AsyncSession,
    *,
    evidence_id: uuid.UUID,
    actor_id: uuid.UUID,
    actor_ip: str | None,
) -> EvidenceVerifyView:
    evidence = await get_evidence_row(session, evidence_id)
    content = await _evidence_bytes(session, evidence)
    actual = hashlib.sha256(content).hexdigest()
    matched = actual == evidence.sha256
    verified_at = utc_now()
    await _custody(
        session,
        evidence_id=evidence.id,
        action="verified",
        actor_id=actor_id,
        detail={"expected_sha256": evidence.sha256, "actual_sha256": actual},
        sha256=actual,
        matched=matched,
    )
    await write_audit(
        session,
        action="evidence.verified",
        actor_user_id=actor_id,
        target_type="evidence",
        target_id=evidence.id,
        source_ip=actor_ip,
        context={"matched": matched, "sha256": actual},
    )
    await session.commit()
    return EvidenceVerifyView(
        evidence_id=evidence.id,
        expected_sha256=evidence.sha256,
        actual_sha256=actual,
        matched=matched,
        verified_at=verified_at,
        limitations=list(LIMITATIONS),
    )


async def _authorize_evidence_for_download(
    session: AsyncSession,
    *,
    evidence_id: uuid.UUID,
    principal: Any | None,
    actor_ip: str | None,
    path: str | None,
) -> Evidence:
    async def load() -> Evidence | None:
        return await session.get(Evidence, evidence_id)

    if principal is None:
        row = await load()
        if row is None:
            raise AppError(404, NOT_FOUND, "evidence was not found")
        return row
    return await authorize_object(
        session,
        actor=principal,
        permission="evidence.read",
        resource_type="evidence",
        resource_id=evidence_id,
        load=load,
        source_ip=actor_ip,
        path=path,
    )


async def download_evidence(
    session: AsyncSession,
    *,
    evidence_id: uuid.UUID,
    actor_id: uuid.UUID,
    actor_ip: str | None,
    principal: Any | None = None,
    path: str | None = None,
) -> EvidenceDownloadView:
    try:
        evidence = await _authorize_evidence_for_download(
            session,
            evidence_id=evidence_id,
            principal=principal,
            actor_ip=actor_ip,
            path=path,
        )
        content = await _evidence_bytes(session, evidence)
    except AppError as exc:
        await record_authorization_audit(
            session,
            action="evidence.download_denied",
            actor_user_id=actor_id,
            source_ip=actor_ip,
            context={
                "resource_type": "evidence",
                "resource_id": str(evidence_id),
                "path": path or "unknown",
                "reason": exc.code,
            },
        )
        raise
    await _custody(
        session,
        evidence_id=evidence.id,
        action="exported",
        actor_id=actor_id,
        detail={"byte_size": len(content), "sha256": evidence.sha256},
        sha256=evidence.sha256,
        matched=True,
    )
    await write_audit(
        session,
        action="evidence.exported",
        actor_user_id=actor_id,
        target_type="evidence",
        target_id=evidence.id,
        source_ip=actor_ip,
        context={"sha256": evidence.sha256, "byte_size": len(content)},
    )
    await session.commit()
    return EvidenceDownloadView(
        evidence_id=evidence.id,
        filename=evidence.original_filename or f"{evidence.id}.json",
        mime_type=evidence.mime_type or "application/octet-stream",
        content_base64=base64.b64encode(content).decode("ascii"),
        sha256=evidence.sha256,
        limitations=[*LIMITATIONS, _DOWNLOAD_LIMITATION],
    )
