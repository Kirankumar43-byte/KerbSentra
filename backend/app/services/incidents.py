from __future__ import annotations

import uuid
from typing import Any, Literal, cast

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.core.time import utc_now
from app.models import (
    Alert,
    AuditLog,
    Evidence,
    Incident,
    IncidentEvent,
    IncidentNote,
    NormalizedEvent,
    ResponseApproval,
    ResponseExecution,
)
from app.schemas.incident import (
    IncidentCreateRequest,
    IncidentEventCreateRequest,
    IncidentEventView,
    IncidentListResponse,
    IncidentNoteView,
    IncidentReportView,
    IncidentSeverity,
    IncidentStatus,
    IncidentTimelineItem,
    IncidentTimelineResponse,
    IncidentTransitionRequest,
    IncidentView,
)
from app.services.audit import write_audit

LIMITATIONS = [
    "Incidents are built from stored alerts and events; live telemetry is not collected here.",
    "Status transitions are recorded locally and do not change external systems.",
    "Response records are simulation-only unless separately authorized outside Phase 9.",
]

_ALLOWED_TRANSITIONS: dict[IncidentStatus, frozenset[IncidentStatus]] = {
    "new": frozenset({"investigating", "closed"}),
    "investigating": frozenset({"contained_simulated", "closed"}),
    "contained_simulated": frozenset({"closed"}),
    "closed": frozenset(),
}


async def get_incident_row(session: AsyncSession, incident_id: uuid.UUID) -> Incident:
    incident = await session.get(Incident, incident_id)
    if incident is None:
        raise AppError(404, "incident_not_found", "incident not found")
    return incident


async def _incident_view(session: AsyncSession, incident: Incident) -> IncidentView:
    links = await session.execute(
        select(IncidentEvent).where(IncidentEvent.incident_id == incident.id)
    )
    rows = links.scalars().all()
    evidence = await session.execute(select(Evidence.id).where(Evidence.incident_id == incident.id))
    return IncidentView(
        id=incident.id,
        title=incident.title,
        severity=cast(IncidentSeverity, incident.severity),
        status=cast(IncidentStatus, incident.status),
        assigned_to=incident.assigned_to,
        opened_by=incident.opened_by,
        closed_at=incident.closed_at,
        closure_summary=incident.closure_summary,
        created_at=incident.created_at,
        updated_at=incident.updated_at,
        alert_ids=[row.alert_id for row in rows if row.alert_id is not None],
        normalized_event_ids=[
            row.normalized_event_id for row in rows if row.normalized_event_id is not None
        ],
        evidence_count=len(evidence.scalars().all()),
    )


async def list_incidents(
    session: AsyncSession,
    *,
    status: str | None,
    severity: str | None,
    limit: int,
    cursor: str | None,
) -> IncidentListResponse:
    offset = 0
    if cursor is not None:
        try:
            offset = int(cursor)
        except ValueError as exc:
            raise AppError(400, "incident.invalid_cursor", "invalid cursor") from exc
        if offset < 0:
            raise AppError(400, "incident.invalid_cursor", "invalid cursor")
    query = select(Incident).order_by(Incident.created_at.desc(), Incident.id.desc())
    if status is not None:
        query = query.where(Incident.status == status)
    if severity is not None:
        query = query.where(Incident.severity == severity)
    result = await session.execute(query.limit(limit + 1).offset(offset))
    rows = result.scalars().all()
    items = [await _incident_view(session, row) for row in rows[:limit]]
    next_cursor = str(offset + limit) if len(rows) > limit else None
    return IncidentListResponse(items=items, next_cursor=next_cursor, limitations=list(LIMITATIONS))


async def create_incident(
    session: AsyncSession,
    *,
    actor_id: uuid.UUID,
    actor_ip: str | None,
    payload: IncidentCreateRequest,
) -> IncidentView:
    if payload.alert_id is not None:
        alert = await session.get(Alert, payload.alert_id)
        if alert is None:
            raise AppError(404, "incident.alert_not_found", "alert not found")
    if payload.normalized_event_id is not None:
        event = await session.get(NormalizedEvent, payload.normalized_event_id)
        if event is None:
            raise AppError(404, "incident.event_not_found", "normalized event not found")
    incident = Incident(
        title=payload.title.strip(),
        severity=payload.severity,
        status="new",
        opened_by=actor_id,
    )
    session.add(incident)
    await session.flush()
    if payload.alert_id is not None:
        session.add(
            IncidentEvent(
                incident_id=incident.id,
                alert_id=payload.alert_id,
                relation="trigger",
                added_by=actor_id,
            )
        )
    if payload.normalized_event_id is not None:
        session.add(
            IncidentEvent(
                incident_id=incident.id,
                normalized_event_id=payload.normalized_event_id,
                relation="context",
                added_by=actor_id,
            )
        )
    await write_audit(
        session,
        action="incident.created",
        actor_user_id=actor_id,
        target_type="incident",
        target_id=incident.id,
        source_ip=actor_ip,
        context={
            "title": incident.title,
            "severity": incident.severity,
            "alert_id": str(payload.alert_id) if payload.alert_id else None,
            "normalized_event_id": (
                str(payload.normalized_event_id) if payload.normalized_event_id else None
            ),
        },
    )
    view = await _incident_view(session, incident)
    await session.commit()
    return view


async def get_incident(session: AsyncSession, incident_id: uuid.UUID) -> IncidentView:
    incident = await get_incident_row(session, incident_id)
    return await _incident_view(session, incident)


async def add_incident_note(
    session: AsyncSession,
    *,
    incident_id: uuid.UUID,
    body: str,
    actor_id: uuid.UUID,
    actor_ip: str | None,
) -> IncidentNoteView:
    incident = await get_incident_row(session, incident_id)
    note = IncidentNote(
        incident_id=incident.id,
        author_user_id=actor_id,
        body=body.strip(),
    )
    session.add(note)
    await write_audit(
        session,
        action="incident.note_added",
        actor_user_id=actor_id,
        target_type="incident",
        target_id=incident.id,
        source_ip=actor_ip,
        context={"note_id": str(note.id)},
    )
    await session.flush()
    view = IncidentNoteView.model_validate(note)
    await session.commit()
    return view


async def list_incident_notes(
    session: AsyncSession, incident_id: uuid.UUID
) -> list[IncidentNoteView]:
    await get_incident_row(session, incident_id)
    result = await session.execute(
        select(IncidentNote)
        .where(IncidentNote.incident_id == incident_id)
        .order_by(IncidentNote.created_at, IncidentNote.id)
    )
    return [IncidentNoteView.model_validate(row) for row in result.scalars().all()]


async def add_incident_event(
    session: AsyncSession,
    *,
    incident_id: uuid.UUID,
    payload: IncidentEventCreateRequest,
    actor_id: uuid.UUID,
    actor_ip: str | None,
) -> IncidentEventView:
    incident = await get_incident_row(session, incident_id)
    if payload.alert_id is not None:
        alert = await session.get(Alert, payload.alert_id)
        if alert is None:
            raise AppError(404, "incident.alert_not_found", "alert not found")
    if payload.normalized_event_id is not None:
        event = await session.get(NormalizedEvent, payload.normalized_event_id)
        if event is None:
            raise AppError(404, "incident.event_not_found", "normalized event not found")
    existing_query = select(IncidentEvent).where(IncidentEvent.incident_id == incident.id)
    if payload.alert_id is not None:
        existing_query = existing_query.where(IncidentEvent.alert_id == payload.alert_id)
    else:
        existing_query = existing_query.where(
            IncidentEvent.normalized_event_id == payload.normalized_event_id
        )
    existing = await session.execute(existing_query)
    if existing.scalars().first() is not None:
        raise AppError(409, "incident.event_already_linked", "event is already linked")
    link = IncidentEvent(
        incident_id=incident.id,
        alert_id=payload.alert_id,
        normalized_event_id=payload.normalized_event_id,
        relation=payload.relation,
        added_by=actor_id,
    )
    session.add(link)
    await write_audit(
        session,
        action="incident.event_added",
        actor_user_id=actor_id,
        target_type="incident",
        target_id=incident.id,
        source_ip=actor_ip,
        context={
            "event_link_id": str(link.id),
            "relation": link.relation,
            "alert_id": str(payload.alert_id) if payload.alert_id else None,
            "normalized_event_id": (
                str(payload.normalized_event_id) if payload.normalized_event_id else None
            ),
        },
    )
    try:
        await session.flush()
    except Exception:
        await session.rollback()
        raise AppError(409, "incident.event_already_linked", "event is already linked") from None
    view = IncidentEventView.model_validate(link)
    await session.commit()
    return view


async def list_incident_events(
    session: AsyncSession, incident_id: uuid.UUID
) -> list[IncidentEventView]:
    await get_incident_row(session, incident_id)
    result = await session.execute(
        select(IncidentEvent)
        .where(IncidentEvent.incident_id == incident_id)
        .order_by(IncidentEvent.created_at, IncidentEvent.id)
    )
    return [IncidentEventView.model_validate(row) for row in result.scalars().all()]


async def transition_incident(
    session: AsyncSession,
    *,
    incident_id: uuid.UUID,
    payload: IncidentTransitionRequest,
    actor_id: uuid.UUID,
    actor_ip: str | None,
) -> IncidentView:
    incident = await get_incident_row(session, incident_id)
    current = cast(IncidentStatus, incident.status)
    target = payload.status
    if target not in _ALLOWED_TRANSITIONS[current]:
        raise AppError(
            409,
            "incident.invalid_transition",
            f"transition from {current} to {target} is not allowed",
        )
    previous = incident.status
    incident.status = target
    if target == "closed":
        incident.closed_at = utc_now()
        incident.closure_summary = payload.summary.strip() if payload.summary else None
    await write_audit(
        session,
        action="incident.transitioned",
        actor_user_id=actor_id,
        target_type="incident",
        target_id=incident.id,
        source_ip=actor_ip,
        context={
            "from": previous,
            "to": target,
            "summary": payload.summary.strip() if payload.summary else None,
        },
    )
    await session.refresh(incident)
    view = await _incident_view(session, incident)
    await session.commit()
    return view


def _timeline_item(
    *,
    identifier: uuid.UUID,
    kind: Literal["incident", "event", "note", "evidence", "transition", "response"],
    at: Any,
    summary: str,
    details: dict[str, Any] | None = None,
) -> IncidentTimelineItem:
    return IncidentTimelineItem(
        id=identifier,
        kind=kind,
        at=at,
        summary=summary,
        details=details or {},
    )


async def incident_timeline(
    session: AsyncSession, incident_id: uuid.UUID
) -> IncidentTimelineResponse:
    incident = await get_incident_row(session, incident_id)
    items: list[IncidentTimelineItem] = [
        _timeline_item(
            identifier=incident.id,
            kind="incident",
            at=incident.created_at,
            summary=f"Incident opened: {incident.title}",
            details={"severity": incident.severity},
        )
    ]
    event_rows = await session.execute(
        select(IncidentEvent).where(IncidentEvent.incident_id == incident_id)
    )
    for row in event_rows.scalars().all():
        items.append(
            _timeline_item(
                identifier=row.id,
                kind="event",
                at=row.created_at,
                summary=f"Event linked as {row.relation}",
                details={
                    "alert_id": str(row.alert_id) if row.alert_id else None,
                    "normalized_event_id": (
                        str(row.normalized_event_id) if row.normalized_event_id else None
                    ),
                },
            )
        )
    note_rows = await session.execute(
        select(IncidentNote).where(IncidentNote.incident_id == incident_id)
    )
    for row in note_rows.scalars().all():
        items.append(
            _timeline_item(
                identifier=row.id,
                kind="note",
                at=row.created_at,
                summary=row.body[:160],
                details={"author_user_id": str(row.author_user_id) if row.author_user_id else None},
            )
        )
    evidence_rows = await session.execute(
        select(Evidence).where(Evidence.incident_id == incident_id)
    )
    for row in evidence_rows.scalars().all():
        items.append(
            _timeline_item(
                identifier=row.id,
                kind="evidence",
                at=row.collected_at,
                summary=f"Evidence collected from {row.source_type}",
                details={"sha256": row.sha256, "source_identifier": row.source_identifier},
            )
        )
    audit_rows = await session.execute(
        select(AuditLog).where(
            AuditLog.target_type == "incident",
            AuditLog.target_id == incident_id,
            AuditLog.action == "incident.transitioned",
        )
    )
    for row in audit_rows.scalars().all():
        items.append(
            _timeline_item(
                identifier=row.id,
                kind="transition",
                at=row.created_at,
                summary=f"Status changed from {row.context.get('from')} to {row.context.get('to')}",
                details=dict(row.context),
            )
        )
    approval_rows = await session.execute(
        select(ResponseApproval).where(ResponseApproval.incident_id == incident_id)
    )
    for row in approval_rows.scalars().all():
        items.append(
            _timeline_item(
                identifier=row.id,
                kind="response",
                at=row.created_at,
                summary=f"Response request {row.status}",
                details={"playbook_id": str(row.playbook_id), "status": row.status},
            )
        )
    execution_rows = await session.execute(
        select(ResponseExecution).where(ResponseExecution.incident_id == incident_id)
    )
    for row in execution_rows.scalars().all():
        items.append(
            _timeline_item(
                identifier=row.id,
                kind="response",
                at=row.started_at,
                summary=f"Simulated response {row.status}",
                details={"mode": row.mode, "status": row.status},
            )
        )
    items.sort(key=lambda item: (item.at, item.id))
    return IncidentTimelineResponse(
        incident_id=incident_id, items=items, limitations=list(LIMITATIONS)
    )


async def incident_report(session: AsyncSession, incident_id: uuid.UUID) -> IncidentReportView:
    incident = await get_incident(session, incident_id)
    timeline = await incident_timeline(session, incident_id)
    evidence = await session.execute(select(Evidence.id).where(Evidence.incident_id == incident_id))
    return IncidentReportView(
        incident=incident,
        timeline=timeline,
        evidence_ids=list(evidence.scalars().all()),
        limitations=list(LIMITATIONS),
    )
