from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    Principal,
    client_ip,
    require_audited_permission,
    require_permission,
)
from app.core.authorization import authorize_object
from app.core.config import get_settings
from app.core.db import get_session
from app.core.errors import AppError
from app.core.permissions import PermissionName
from app.schemas.ai import (
    InvestigationCreateRequest,
    InvestigationRunListResponse,
    InvestigationRunView,
)
from app.schemas.evidence import (
    EvidenceCustodyResponse,
    EvidenceDownloadView,
    EvidenceListResponse,
    EvidenceUploadRequest,
    EvidenceVerifyView,
    EvidenceView,
)
from app.schemas.incident import (
    IncidentCreateRequest,
    IncidentEventCreateRequest,
    IncidentEventView,
    IncidentListResponse,
    IncidentNoteCreateRequest,
    IncidentNoteView,
    IncidentReportView,
    IncidentTimelineResponse,
    IncidentTransitionRequest,
    IncidentView,
)
from app.schemas.ingestion import DataClass
from app.services.ai_investigation import list_investigation_runs, run_investigation
from app.services.evidence import (
    collect_event_evidence,
    download_evidence,
    evidence_custody,
    get_evidence,
    list_incident_evidence,
    upload_evidence,
    upload_raw_evidence,
    verify_evidence,
)
from app.services.incidents import (
    add_incident_event,
    add_incident_note,
    create_incident,
    get_incident,
    get_incident_row,
    incident_report,
    incident_timeline,
    list_incident_events,
    list_incident_notes,
    list_incidents,
    transition_incident,
)

settings = get_settings()
router = APIRouter(prefix="/incidents", tags=["incidents"])
evidence_router = APIRouter(prefix="/evidence", tags=["evidence"])


def _json_upload_body_limit() -> int:
    return 4 * ((settings.evidence_max_upload_bytes + 2) // 3) + 4_096


async def _read_limited_body(request: Request, limit: int) -> bytes:
    declared = request.headers.get("content-length")
    if declared is not None:
        try:
            declared_bytes = int(declared)
        except ValueError as exc:
            raise AppError(400, "evidence.invalid_length", "invalid content length") from exc
        if declared_bytes > limit:
            raise AppError(413, "evidence.too_large", "uploaded evidence exceeds the size limit")
    chunks: list[bytes] = []
    total = 0
    async for chunk in request.stream():
        total += len(chunk)
        if total > limit:
            raise AppError(413, "evidence.too_large", "uploaded evidence exceeds the size limit")
        chunks.append(chunk)
    return b"".join(chunks)


@router.get("", response_model=IncidentListResponse)
async def list_incidents_route(
    _principal: Annotated[
        Principal,
        Depends(
            require_audited_permission(PermissionName.INCIDENTS_READ.value, "incident.read_denied")
        ),
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
    status: Annotated[str | None, Query(max_length=24)] = None,
    severity: Annotated[str | None, Query(max_length=16)] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    cursor: str | None = None,
) -> IncidentListResponse:
    return await list_incidents(
        session, status=status, severity=severity, limit=limit, cursor=cursor
    )


@router.post("", response_model=IncidentView, status_code=201)
async def create_incident_route(
    payload: IncidentCreateRequest,
    request: Request,
    principal: Annotated[
        Principal,
        Depends(
            require_audited_permission(
                PermissionName.INCIDENTS_WRITE.value, "incident.write_denied"
            )
        ),
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> IncidentView:
    return await create_incident(
        session,
        actor_id=principal.user.id,
        actor_ip=client_ip(request),
        payload=payload,
    )


@router.get("/{incident_id}", response_model=IncidentView)
async def get_incident_route(
    incident_id: uuid.UUID,
    _principal: Annotated[
        Principal,
        Depends(
            require_audited_permission(PermissionName.INCIDENTS_READ.value, "incident.read_denied")
        ),
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> IncidentView:
    return await get_incident(session, incident_id)


@router.post("/{incident_id}/notes", response_model=IncidentNoteView, status_code=201)
async def add_incident_note_route(
    incident_id: uuid.UUID,
    payload: IncidentNoteCreateRequest,
    request: Request,
    principal: Annotated[
        Principal,
        Depends(
            require_audited_permission(
                PermissionName.INCIDENTS_WRITE.value, "incident.write_denied"
            )
        ),
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> IncidentNoteView:
    return await add_incident_note(
        session,
        incident_id=incident_id,
        body=payload.body,
        actor_id=principal.user.id,
        actor_ip=client_ip(request),
    )


@router.get("/{incident_id}/notes", response_model=list[IncidentNoteView])
async def list_incident_notes_route(
    incident_id: uuid.UUID,
    _principal: Annotated[
        Principal,
        Depends(
            require_audited_permission(PermissionName.INCIDENTS_READ.value, "incident.read_denied")
        ),
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[IncidentNoteView]:
    return await list_incident_notes(session, incident_id)


@router.post("/{incident_id}/events", response_model=IncidentEventView, status_code=201)
async def add_incident_event_route(
    incident_id: uuid.UUID,
    payload: IncidentEventCreateRequest,
    request: Request,
    principal: Annotated[
        Principal,
        Depends(
            require_audited_permission(
                PermissionName.INCIDENTS_WRITE.value, "incident.write_denied"
            )
        ),
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> IncidentEventView:
    return await add_incident_event(
        session,
        incident_id=incident_id,
        payload=payload,
        actor_id=principal.user.id,
        actor_ip=client_ip(request),
    )


@router.get("/{incident_id}/events", response_model=list[IncidentEventView])
async def list_incident_events_route(
    incident_id: uuid.UUID,
    _principal: Annotated[
        Principal,
        Depends(
            require_audited_permission(PermissionName.INCIDENTS_READ.value, "incident.read_denied")
        ),
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> list[IncidentEventView]:
    return await list_incident_events(session, incident_id)


@router.post("/{incident_id}/transitions", response_model=IncidentView)
async def transition_incident_route(
    incident_id: uuid.UUID,
    payload: IncidentTransitionRequest,
    request: Request,
    principal: Annotated[
        Principal,
        Depends(
            require_audited_permission(
                PermissionName.INCIDENTS_WRITE.value, "incident.write_denied"
            )
        ),
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> IncidentView:
    return await transition_incident(
        session,
        incident_id=incident_id,
        payload=payload,
        actor_id=principal.user.id,
        actor_ip=client_ip(request),
    )


@router.get("/{incident_id}/timeline", response_model=IncidentTimelineResponse)
async def incident_timeline_route(
    incident_id: uuid.UUID,
    _principal: Annotated[
        Principal,
        Depends(
            require_audited_permission(PermissionName.INCIDENTS_READ.value, "incident.read_denied")
        ),
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> IncidentTimelineResponse:
    return await incident_timeline(session, incident_id)


@router.get("/{incident_id}/report", response_model=IncidentReportView)
async def incident_report_route(
    incident_id: uuid.UUID,
    _principal: Annotated[
        Principal,
        Depends(
            require_audited_permission(PermissionName.INCIDENTS_READ.value, "incident.read_denied")
        ),
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> IncidentReportView:
    return await incident_report(session, incident_id)


@router.get("/{incident_id}/evidence", response_model=EvidenceListResponse)
async def list_incident_evidence_route(
    incident_id: uuid.UUID,
    _principal: Annotated[
        Principal,
        Depends(
            require_audited_permission(PermissionName.EVIDENCE_READ.value, "evidence.read_denied")
        ),
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> EvidenceListResponse:
    return await list_incident_evidence(session, incident_id)


@router.post("/{incident_id}/evidence/event", response_model=EvidenceView, status_code=201)
async def collect_event_evidence_route(
    incident_id: uuid.UUID,
    normalized_event_id: uuid.UUID,
    request: Request,
    principal: Annotated[
        Principal,
        Depends(
            require_audited_permission(PermissionName.EVIDENCE_WRITE.value, "evidence.write_denied")
        ),
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> EvidenceView:
    return await collect_event_evidence(
        session,
        incident_id=incident_id,
        normalized_event_id=normalized_event_id,
        actor_id=principal.user.id,
        actor_ip=client_ip(request),
    )


@router.post("/{incident_id}/evidence", response_model=EvidenceView, status_code=201)
async def upload_evidence_route(
    incident_id: uuid.UUID,
    request: Request,
    principal: Annotated[
        Principal,
        Depends(
            require_audited_permission(PermissionName.EVIDENCE_WRITE.value, "evidence.write_denied")
        ),
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
    filename: str | None = Query(default=None, max_length=255),
    mime_type: str | None = Query(default=None, max_length=128),
    data_class: DataClass | None = None,
    note: str | None = Query(default=None, max_length=1_000),
) -> EvidenceView:
    content_type = request.headers.get("content-type", "").lower()
    if "application/json" in content_type:
        body = await _read_limited_body(request, _json_upload_body_limit())
        try:
            payload = EvidenceUploadRequest.model_validate_json(body)
        except ValidationError as exc:
            details = [
                {
                    "location": ".".join(str(part) for part in error.get("loc", [])),
                    "message": str(error.get("msg", "invalid value")),
                    "type": str(error.get("type", "validation_error")),
                }
                for error in exc.errors()
            ]
            raise AppError(
                422,
                "validation_error",
                "request validation failed",
                details=details,
            ) from exc
        return await upload_evidence(
            session,
            incident_id=incident_id,
            payload=payload,
            actor_id=principal.user.id,
            actor_ip=client_ip(request),
        )
    if not filename or not mime_type or data_class is None:
        raise AppError(
            400,
            "evidence.upload_metadata_required",
            "filename, mime_type, and data_class are required for raw uploads",
        )
    content = await _read_limited_body(request, settings.evidence_max_upload_bytes)
    return await upload_raw_evidence(
        session,
        incident_id=incident_id,
        content=content,
        filename=filename,
        mime_type=mime_type,
        data_class=data_class,
        note=note,
        actor_id=principal.user.id,
        actor_ip=client_ip(request),
    )


@router.post("/{incident_id}/investigations", response_model=InvestigationRunView, status_code=201)
async def create_incident_investigation_route(
    incident_id: uuid.UUID,
    payload: InvestigationCreateRequest,
    request: Request,
    principal: Annotated[
        Principal,
        Depends(
            require_audited_permission(PermissionName.INCIDENTS_READ.value, "incident.read_denied")
        ),
    ],
    _ai_principal: Annotated[
        Principal, Depends(require_permission(PermissionName.AI_INVOKE.value))
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> InvestigationRunView:
    async def load_incident() -> object | None:
        try:
            return await get_incident_row(session, incident_id)
        except AppError as error:
            if error.status_code == 404:
                return None
            raise

    await authorize_object(
        session,
        actor=principal,
        permission=PermissionName.INCIDENTS_READ.value,
        resource_type="incident",
        resource_id=incident_id,
        load=load_incident,
        source_ip=client_ip(request),
        path=request.url.path,
    )
    if payload.incident_id is not None and payload.incident_id != incident_id:
        raise AppError(
            400, "incident.investigation_mismatch", "incident_id does not match the path"
        )
    payload = payload.model_copy(update={"incident_id": incident_id})
    return await run_investigation(
        session,
        actor_id=principal.user.id,
        actor_ip=client_ip(request),
        payload=payload,
    )


@router.get("/{incident_id}/investigations", response_model=InvestigationRunListResponse)
async def list_incident_investigations_route(
    incident_id: uuid.UUID,
    _principal: Annotated[
        Principal,
        Depends(
            require_audited_permission(PermissionName.INCIDENTS_READ.value, "incident.read_denied")
        ),
    ],
    _ai_principal: Annotated[Principal, Depends(require_permission(PermissionName.AI_READ.value))],
    session: Annotated[AsyncSession, Depends(get_session)],
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
    cursor: str | None = None,
) -> InvestigationRunListResponse:
    await get_incident_row(session, incident_id)
    return await list_investigation_runs(
        session,
        subject_type=None,
        subject_id=None,
        incident_id=incident_id,
        limit=limit,
        cursor=cursor,
    )


@evidence_router.get("/{evidence_id}", response_model=EvidenceView)
async def get_evidence_route(
    evidence_id: uuid.UUID,
    _principal: Annotated[
        Principal,
        Depends(
            require_audited_permission(PermissionName.EVIDENCE_READ.value, "evidence.read_denied")
        ),
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> EvidenceView:
    return await get_evidence(session, evidence_id)


@evidence_router.get("/{evidence_id}/download", response_model=EvidenceDownloadView)
async def download_evidence_route(
    evidence_id: uuid.UUID,
    request: Request,
    principal: Annotated[
        Principal,
        Depends(
            require_audited_permission(PermissionName.EVIDENCE_READ.value, "evidence.read_denied")
        ),
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> EvidenceDownloadView:
    return await download_evidence(
        session,
        evidence_id=evidence_id,
        actor_id=principal.user.id,
        actor_ip=client_ip(request),
        principal=principal,
        path=request.url.path,
    )


@evidence_router.post("/{evidence_id}/verify", response_model=EvidenceVerifyView)
async def verify_evidence_route(
    evidence_id: uuid.UUID,
    request: Request,
    principal: Annotated[
        Principal,
        Depends(
            require_audited_permission(PermissionName.EVIDENCE_WRITE.value, "evidence.write_denied")
        ),
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> EvidenceVerifyView:
    return await verify_evidence(
        session,
        evidence_id=evidence_id,
        actor_id=principal.user.id,
        actor_ip=client_ip(request),
    )


@evidence_router.get("/{evidence_id}/custody", response_model=EvidenceCustodyResponse)
async def evidence_custody_route(
    evidence_id: uuid.UUID,
    _principal: Annotated[
        Principal,
        Depends(
            require_audited_permission(PermissionName.EVIDENCE_READ.value, "evidence.read_denied")
        ),
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> EvidenceCustodyResponse:
    return await evidence_custody(session, evidence_id)
