from fastapi import APIRouter

from app.api.v1 import (
    admin,
    ai_investigation,
    alerts,
    analytics,
    assets,
    auth,
    correlations,
    coverage,
    events,
    health,
    identities,
    identity_investigation,
    incidents,
    ingestion,
    integrations,
    intel,
    lab,
    mfa,
    response,
    rules,
    telemetry,
    timeline,
    workbench,
)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(mfa.router)
api_router.include_router(admin.router)
api_router.include_router(ingestion.router)
api_router.include_router(events.router)
api_router.include_router(telemetry.router)
api_router.include_router(rules.router)
api_router.include_router(alerts.router)
api_router.include_router(coverage.router)
api_router.include_router(integrations.router)
api_router.include_router(lab.router)
api_router.include_router(identities.router)
api_router.include_router(assets.router)
api_router.include_router(analytics.router)
api_router.include_router(identity_investigation.router)
api_router.include_router(identity_investigation.asset_router)
api_router.include_router(correlations.router)
api_router.include_router(timeline.router)
api_router.include_router(ai_investigation.router)
api_router.include_router(ai_investigation.configuration_router)
api_router.include_router(incidents.router)
api_router.include_router(incidents.evidence_router)
api_router.include_router(response.playbooks_router)
api_router.include_router(response.router)
api_router.include_router(intel.router)
api_router.include_router(workbench.router)
api_router.include_router(workbench.feedback_router)
