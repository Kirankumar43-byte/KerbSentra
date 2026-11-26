from __future__ import annotations

from enum import StrEnum


class RoleName(StrEnum):
    SUPER_ADMINISTRATOR = "Super Administrator"
    SOC_ADMINISTRATOR = "SOC Administrator"
    SOC_ANALYST = "SOC Analyst"
    SOC_VIEWER = "SOC Viewer"


class PermissionName(StrEnum):
    USERS_READ = "users.read"
    USERS_WRITE = "users.write"
    SESSIONS_READ = "sessions.read"
    SESSIONS_REVOKE = "sessions.revoke"
    AUDIT_READ = "audit.read"
    EVENTS_READ = "events.read"
    EVENTS_RAW_READ = "events.raw.read"
    TELEMETRY_READ = "telemetry.read"
    RULES_READ = "rules.read"
    RULES_WRITE = "rules.write"
    RULES_REPLAY = "rules.replay"
    ALERTS_READ = "alerts.read"
    ALERTS_FEEDBACK = "alerts.feedback"
    INTEGRATIONS_READ = "integrations.read"
    INTEGRATIONS_WRITE = "integrations.write"
    INTEGRATIONS_SYNC = "integrations.sync"
    IDENTITIES_READ = "identities.read"
    ASSETS_READ = "assets.read"
    LAB_AUTHORIZE = "lab.authorize"
    GRAPH_READ = "graph.read"
    ANALYTICS_REPLAY = "analytics.replay"
    AI_INVOKE = "ai.invoke"
    AI_READ = "ai.read"
    AI_CONFIGURE = "ai.configure"
    INCIDENTS_READ = "incidents.read"
    INCIDENTS_WRITE = "incidents.write"
    EVIDENCE_READ = "evidence.read"
    EVIDENCE_WRITE = "evidence.write"
    RESPONSE_READ = "response.read"
    RESPONSE_REQUEST = "response.request"
    RESPONSE_APPROVE = "response.approve"
    RESPONSE_EXECUTE = "response.execute"
    INTEL_READ = "intel.read"
    INTEL_WRITE = "intel.write"


PHASE2_PERMISSIONS: tuple[PermissionName, ...] = (
    PermissionName.USERS_READ,
    PermissionName.USERS_WRITE,
    PermissionName.SESSIONS_READ,
    PermissionName.SESSIONS_REVOKE,
    PermissionName.AUDIT_READ,
)

PHASE4_PERMISSIONS: tuple[PermissionName, ...] = (
    PermissionName.EVENTS_READ,
    PermissionName.EVENTS_RAW_READ,
    PermissionName.TELEMETRY_READ,
)

PHASE5_PERMISSIONS: tuple[PermissionName, ...] = (
    PermissionName.RULES_READ,
    PermissionName.RULES_WRITE,
    PermissionName.RULES_REPLAY,
    PermissionName.ALERTS_READ,
    PermissionName.ALERTS_FEEDBACK,
)

PHASE6_PERMISSIONS: tuple[PermissionName, ...] = (
    PermissionName.INTEGRATIONS_READ,
    PermissionName.INTEGRATIONS_WRITE,
    PermissionName.INTEGRATIONS_SYNC,
    PermissionName.IDENTITIES_READ,
    PermissionName.ASSETS_READ,
    PermissionName.LAB_AUTHORIZE,
)

PHASE7_PERMISSIONS: tuple[PermissionName, ...] = (
    PermissionName.GRAPH_READ,
    PermissionName.ANALYTICS_REPLAY,
)

PHASE8_PERMISSIONS: tuple[PermissionName, ...] = (
    PermissionName.AI_INVOKE,
    PermissionName.AI_READ,
    PermissionName.AI_CONFIGURE,
)

PHASE9_PERMISSIONS: tuple[PermissionName, ...] = (
    PermissionName.INCIDENTS_READ,
    PermissionName.INCIDENTS_WRITE,
    PermissionName.EVIDENCE_READ,
    PermissionName.EVIDENCE_WRITE,
    PermissionName.RESPONSE_READ,
    PermissionName.RESPONSE_REQUEST,
    PermissionName.RESPONSE_APPROVE,
    PermissionName.RESPONSE_EXECUTE,
)

PHASE10_PERMISSIONS: tuple[PermissionName, ...] = (
    PermissionName.INTEL_READ,
    PermissionName.INTEL_WRITE,
)

ALL_PERMISSIONS: tuple[PermissionName, ...] = (
    PHASE2_PERMISSIONS
    + PHASE4_PERMISSIONS
    + PHASE5_PERMISSIONS
    + PHASE6_PERMISSIONS
    + PHASE7_PERMISSIONS
    + PHASE8_PERMISSIONS
    + PHASE9_PERMISSIONS
    + PHASE10_PERMISSIONS
)

ROLE_PERMISSIONS: dict[RoleName, tuple[PermissionName, ...]] = {
    RoleName.SUPER_ADMINISTRATOR: ALL_PERMISSIONS,
    RoleName.SOC_ADMINISTRATOR: tuple(
        permission for permission in ALL_PERMISSIONS if permission != PermissionName.LAB_AUTHORIZE
    ),
    RoleName.SOC_ANALYST: (
        PermissionName.EVENTS_READ,
        PermissionName.TELEMETRY_READ,
        PermissionName.RULES_READ,
        PermissionName.ALERTS_READ,
        PermissionName.ALERTS_FEEDBACK,
        PermissionName.INTEGRATIONS_READ,
        PermissionName.IDENTITIES_READ,
        PermissionName.ASSETS_READ,
        PermissionName.GRAPH_READ,
        PermissionName.AI_INVOKE,
        PermissionName.AI_READ,
        PermissionName.INCIDENTS_READ,
        PermissionName.INCIDENTS_WRITE,
        PermissionName.EVIDENCE_READ,
        PermissionName.EVIDENCE_WRITE,
        PermissionName.RESPONSE_READ,
        PermissionName.RESPONSE_REQUEST,
        PermissionName.INTEL_READ,
        PermissionName.INTEL_WRITE,
    ),
    RoleName.SOC_VIEWER: (
        PermissionName.EVENTS_READ,
        PermissionName.TELEMETRY_READ,
        PermissionName.RULES_READ,
        PermissionName.ALERTS_READ,
        PermissionName.INTEGRATIONS_READ,
        PermissionName.IDENTITIES_READ,
        PermissionName.ASSETS_READ,
        PermissionName.GRAPH_READ,
        PermissionName.AI_READ,
        PermissionName.INCIDENTS_READ,
        PermissionName.EVIDENCE_READ,
        PermissionName.RESPONSE_READ,
        PermissionName.INTEL_READ,
    ),
}
