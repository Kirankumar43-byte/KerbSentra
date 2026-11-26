from __future__ import annotations

import uuid

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.db import async_session_factory
from app.models import AuditLog, Role
from tests.conftest import OperatorAccount, bearer_headers, login


async def test_admin_endpoints_require_authentication(client: AsyncClient) -> None:
    for path in ("/api/v1/admin/users", "/api/v1/admin/sessions", "/api/v1/admin/audit"):
        response = await client.get(path)
        assert response.status_code == 401, path
        assert response.json()["error"]["code"] == "auth.token_invalid"


async def test_viewer_is_forbidden_from_admin_routes(
    client: AsyncClient, soc_viewer: OperatorAccount
) -> None:
    body = await login(client, soc_viewer.email, soc_viewer.password)
    headers = await bearer_headers(str(body["access_token"]))

    listed = await client.get("/api/v1/admin/users", headers=headers)
    assert listed.status_code == 403
    assert listed.json()["error"]["code"] == "authz.function_denied"

    created = await client.post(
        "/api/v1/admin/users",
        headers=headers,
        json={
            "email": "blocked@example.com",
            "display_name": "Blocked",
            "password": "CorrectHorseBatteryStaple9!",
            "roles": ["SOC Viewer"],
        },
    )
    assert created.status_code == 403


async def test_soc_admin_can_manage_users(client: AsyncClient, soc_admin: OperatorAccount) -> None:
    body = await login(client, soc_admin.email, soc_admin.password)
    headers = await bearer_headers(str(body["access_token"]))

    created = await client.post(
        "/api/v1/admin/users",
        headers=headers,
        json={
            "email": "analyst@example.com",
            "display_name": "Security Analyst",
            "password": "CorrectHorseBatteryStaple9!",
            "roles": ["SOC Analyst"],
        },
    )
    assert created.status_code == 201, created.text
    created_body = created.json()
    assert created_body["email"] == "analyst@example.com"
    assert created_body["roles"] == ["SOC Analyst"]
    assert "password" not in created.text.lower()

    listed = await client.get("/api/v1/admin/users", headers=headers)
    assert listed.status_code == 200
    assert any(user["email"] == "analyst@example.com" for user in listed.json())


async def test_super_admin_can_read_all_admin_resources(
    client: AsyncClient, super_admin: OperatorAccount
) -> None:
    body = await login(client, super_admin.email, super_admin.password)
    headers = await bearer_headers(str(body["access_token"]))

    for path in ("/api/v1/admin/users", "/api/v1/admin/sessions", "/api/v1/admin/audit"):
        response = await client.get(path, headers=headers)
        assert response.status_code == 200, path
        assert isinstance(response.json(), list)


async def test_create_user_validation_and_duplicate(
    client: AsyncClient, super_admin: OperatorAccount
) -> None:
    body = await login(client, super_admin.email, super_admin.password)
    headers = await bearer_headers(str(body["access_token"]))
    payload = {
        "email": "duplicate@example.com",
        "display_name": "Duplicate",
        "password": "CorrectHorseBatteryStaple9!",
        "roles": ["SOC Viewer"],
    }

    short_password = await client.post(
        "/api/v1/admin/users",
        headers=headers,
        json={**payload, "password": "short"},
    )
    assert short_password.status_code == 422
    assert short_password.json()["error"]["code"] == "validation_error"

    unknown_role = await client.post(
        "/api/v1/admin/users",
        headers=headers,
        json={**payload, "roles": ["Not A Real Role"]},
    )
    assert unknown_role.status_code == 400
    assert unknown_role.json()["error"]["code"] == "role_unknown"

    created = await client.post("/api/v1/admin/users", headers=headers, json=payload)
    assert created.status_code == 201

    duplicate = await client.post("/api/v1/admin/users", headers=headers, json=payload)
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "user_exists"

    empty_roles = await client.post(
        "/api/v1/admin/users",
        headers=headers,
        json={**payload, "email": "empty@example.com", "roles": []},
    )
    assert empty_roles.status_code == 422


async def test_disable_revokes_sessions_and_self_protection(
    client: AsyncClient, super_admin: OperatorAccount
) -> None:
    admin_login = await login(client, super_admin.email, super_admin.password)
    admin_headers = await bearer_headers(str(admin_login["access_token"]))

    created = await client.post(
        "/api/v1/admin/users",
        headers=admin_headers,
        json={
            "email": "disable.me@example.com",
            "display_name": "Disable Me",
            "password": "CorrectHorseBatteryStaple9!",
            "roles": ["SOC Analyst"],
        },
    )
    assert created.status_code == 201
    target_id = created.json()["id"]
    target_login = await login(client, "disable.me@example.com", "CorrectHorseBatteryStaple9!")
    target_headers = await bearer_headers(str(target_login["access_token"]))
    assert (await client.get("/api/v1/auth/me", headers=target_headers)).status_code == 200

    disabled = await client.patch(
        f"/api/v1/admin/users/{target_id}",
        headers=admin_headers,
        json={"disabled": True},
    )
    assert disabled.status_code == 200
    assert disabled.json()["disabled_at"] is not None
    assert (await client.get("/api/v1/auth/me", headers=target_headers)).status_code == 401

    self_disable = await client.patch(
        f"/api/v1/admin/users/{super_admin.id}",
        headers=admin_headers,
        json={"disabled": True},
    )
    assert self_disable.status_code == 409
    assert self_disable.json()["error"]["code"] == "self_disable"

    self_roles = await client.patch(
        f"/api/v1/admin/users/{super_admin.id}",
        headers=admin_headers,
        json={"roles": ["SOC Viewer"]},
    )
    assert self_roles.status_code == 409
    assert self_roles.json()["error"]["code"] == "self_role_change"

    async with async_session_factory() as session:
        result = await session.execute(select(AuditLog.action))
        actions = list(result.scalars().all())
    assert "user.status_changed" in actions


async def test_revoke_session_and_audit_trail(
    client: AsyncClient, super_admin: OperatorAccount, soc_viewer: OperatorAccount
) -> None:
    admin_login = await login(client, super_admin.email, super_admin.password)
    admin_headers = await bearer_headers(str(admin_login["access_token"]))
    viewer_login = await login(client, soc_viewer.email, soc_viewer.password)
    viewer_headers = await bearer_headers(str(viewer_login["access_token"]))

    listed = await client.get("/api/v1/admin/sessions", headers=admin_headers)
    assert listed.status_code == 200
    viewer_sessions = [
        row
        for row in listed.json()
        if row["user_id"] == soc_viewer.id and row["revoked_at"] is None
    ]
    assert len(viewer_sessions) == 1

    revoked = await client.post(
        f"/api/v1/admin/sessions/{viewer_sessions[0]['id']}/revoke",
        headers=admin_headers,
    )
    assert revoked.status_code == 200
    assert revoked.json()["revoked_at"] is not None
    assert (await client.get("/api/v1/auth/me", headers=viewer_headers)).status_code == 401

    audit = await client.get(
        "/api/v1/admin/audit?action=session.revoked",
        headers=admin_headers,
    )
    assert audit.status_code == 200
    assert any(row["target_id"] == viewer_sessions[0]["family_id"] for row in audit.json())


async def test_unknown_user_and_session_return_404(
    client: AsyncClient, super_admin: OperatorAccount
) -> None:
    body = await login(client, super_admin.email, super_admin.password)
    headers = await bearer_headers(str(body["access_token"]))
    missing = uuid.uuid4()

    user_response = await client.patch(
        f"/api/v1/admin/users/{missing}",
        headers=headers,
        json={"display_name": "Missing"},
    )
    assert user_response.status_code == 404
    assert user_response.json()["error"]["code"] == "user_not_found"

    session_response = await client.post(
        f"/api/v1/admin/sessions/{missing}/revoke",
        headers=headers,
    )
    assert session_response.status_code == 404
    assert session_response.json()["error"]["code"] == "session_not_found"


async def test_seeded_role_permission_matrix() -> None:
    async with async_session_factory() as session:
        result = await session.execute(select(Role).options(selectinload(Role.permissions)))
        roles = {
            role.name: {permission.name for permission in role.permissions}
            for role in result.scalars()
        }

    phase_two = {"audit.read", "sessions.read", "sessions.revoke", "users.read", "users.write"}
    phase_four_read = {"events.read", "telemetry.read"}
    phase_four_admin = phase_four_read | {"events.raw.read"}
    phase_five_read = {"rules.read", "alerts.read"}
    phase_five_admin = phase_five_read | {"rules.write", "rules.replay", "alerts.feedback"}
    phase_six_read = {"integrations.read", "identities.read", "assets.read"}
    phase_six_admin = phase_six_read | {"integrations.write", "integrations.sync"}
    phase_seven_read = {"graph.read"}
    phase_eight_read = {"ai.read"}
    phase_eight_operator = phase_eight_read | {"ai.invoke"}
    phase_nine_read = {"incidents.read", "evidence.read", "response.read"}
    phase_nine_operator = phase_nine_read | {
        "incidents.write",
        "evidence.write",
        "response.request",
    }
    phase_nine_admin = phase_nine_operator | {"response.approve", "response.execute"}
    phase_ten_read = {"intel.read"}
    phase_ten_operator = phase_ten_read | {"intel.write"}
    all_permissions = (
        phase_two
        | phase_four_admin
        | phase_five_admin
        | phase_six_admin
        | {"lab.authorize"}
        | phase_seven_read
        | {"analytics.replay"}
        | phase_eight_operator
        | {"ai.configure"}
        | phase_nine_admin
        | phase_ten_operator
    )
    admin_permissions = all_permissions - {"lab.authorize"}
    assert roles == {
        "Super Administrator": all_permissions,
        "SOC Administrator": admin_permissions,
        "SOC Analyst": (
            phase_four_read
            | phase_five_read
            | {"alerts.feedback"}
            | phase_six_read
            | phase_seven_read
            | phase_eight_operator
            | phase_nine_operator
            | phase_ten_operator
        ),
        "SOC Viewer": (
            phase_four_read
            | phase_five_read
            | phase_six_read
            | phase_seven_read
            | phase_eight_read
            | phase_nine_read
            | phase_ten_read
        ),
    }
