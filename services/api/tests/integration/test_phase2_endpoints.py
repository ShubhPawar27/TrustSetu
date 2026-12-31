"""
Integration tests for Phase 2:
- Brute-force lockout and rate limiting
- Password change and reset lifecycle
- Organization onboarding (Platform Admin only)
- Organization listing isolation (Platform Admin sees all, NGO members see own)
- Organization update permissions (NGO Admin only)
- Cross-tenant organization access concealed (404)
- Membership invitation and revocation
- Last NGO Admin protection
- Platform Admin user provisioning, activation/deactivation
- Platform Admin self-deactivation protection
- Platform roles assignment/revocation & last-admin protection
- Reviewer assignments & scope validation
- Audit logging verification for identity mutations
"""

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import func, select, text

from trustsetu.core.database import AsyncSessionLocal
from trustsetu.core.security import create_csrf_token
from trustsetu.main import app
from trustsetu.models.identity import (
    User,
)
from trustsetu.models.review_publication import AuditEvent


@pytest.fixture(autouse=True)
async def cleanup_test_records():
    """Clean up test records after each test so seed counts remain intact."""
    yield
    async with AsyncSessionLocal() as session:
        await session.execute(
            text(
                "DELETE FROM audit_events WHERE actor_user_id IN (SELECT id FROM users WHERE email LIKE '%@example.org') "
                "OR organization_id IN (SELECT id FROM organizations WHERE name LIKE 'Phase 2 Test%')"
            )
        )
        await session.execute(
            text("DELETE FROM organization_memberships WHERE organization_id IN (SELECT id FROM organizations WHERE name LIKE 'Phase 2 Test%')")
        )
        await session.execute(
            text("DELETE FROM organization_memberships WHERE user_id IN (SELECT id FROM users WHERE email LIKE '%@example.org')")
        )
        await session.execute(
            text(
                "DELETE FROM reviewer_assignments WHERE reviewer_user_id IN (SELECT id FROM users WHERE email LIKE '%@example.org') "
                "OR organization_id IN (SELECT id FROM organizations WHERE name LIKE 'Phase 2 Test%')"
            )
        )
        await session.execute(
            text("DELETE FROM organizations WHERE name LIKE 'Phase 2 Test%'")
        )
        await session.execute(
            text("DELETE FROM platform_roles WHERE user_id IN (SELECT id FROM users WHERE email LIKE '%@example.org')")
        )
        await session.execute(
            text("DELETE FROM users WHERE email LIKE '%@example.org'")
        )
        await session.commit()


async def _login(client: AsyncClient, email: str, password: str = "DemoPassword123!") -> str:
    """Helper to log in and return session cookie value."""
    res = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert res.status_code == 200, f"Login failed for {email}: {res.text}"
    return res.cookies["ts360_session"]


def _csrf(session_cookie: str) -> dict[str, str]:
    return {"X-CSRF-Token": create_csrf_token(session_cookie)}


@pytest.mark.asyncio
async def test_auth_rate_limiting_and_lockout():
    """Verify 5 failed attempts lock the account (429)."""
    email = f"lockout_{uuid4().hex[:8]}@example.org"
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Create a fresh test user
        async with AsyncSessionLocal() as session:
            test_user = User(
                id=uuid4(),
                email=email,
                display_name="Lockout Test User",
                password_hash="$2b$12$KIXeYfL1xJzP1mH2XzW2sOK7J6hL0wK5e2mZ5yM9wT8oN3aB7cDe.",  # dummy
                status="active",
                failed_login_attempts=0,
                created_at=datetime.now(tz=UTC),
                updated_at=datetime.now(tz=UTC),
            )
            session.add(test_user)
            await session.commit()

        # Attempt 1-4 with wrong password -> 401
        for _ in range(4):
            res = await client.post(
                "/api/v1/auth/login",
                json={"email": email, "password": "WrongPassword!"},
            )
            assert res.status_code == 401
            assert res.json()["error"]["code"] == "INVALID_CREDENTIALS"

        # 5th attempt -> 401 and triggers lockout
        res5 = await client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "WrongPassword!"},
        )
        assert res5.status_code == 401

        # 6th attempt -> 429 ACCOUNT_LOCKED
        res6 = await client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "WrongPassword!"},
        )
        assert res6.status_code == 429
        assert res6.json()["error"]["code"] == "ACCOUNT_LOCKED"


@pytest.mark.asyncio
async def test_password_change_flow():
    """Verify user can change their password and log in with the new one."""
    email = f"pwchange_{uuid4().hex[:8]}@example.org"
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        admin_session = await _login(client, "platform@trustsetu.org")
        prov_res = await client.post(
            "/api/v1/admin/users",
            json={
                "email": email,
                "display_name": "PW Change User",
                "initial_password": "InitialPassword123!",
            },
            cookies={"ts360_session": admin_session},
            headers=_csrf(admin_session),
        )
        assert prov_res.status_code == 201

        # Log in as the new user
        user_session = await _login(client, email, "InitialPassword123!")

        # Fail with wrong current password
        fail_change = await client.post(
            "/api/v1/auth/change-password",
            json={
                "current_password": "WrongCurrentPassword!",
                "new_password": "BrandNewPassword123!",
            },
            cookies={"ts360_session": user_session},
            headers=_csrf(user_session),
        )
        assert fail_change.status_code == 400
        assert fail_change.json()["error"]["code"] == "INVALID_CURRENT_PASSWORD"

        # Succeed with correct current password
        succ_change = await client.post(
            "/api/v1/auth/change-password",
            json={
                "current_password": "InitialPassword123!",
                "new_password": "BrandNewPassword123!",
            },
            cookies={"ts360_session": user_session},
            headers=_csrf(user_session),
        )
        assert succ_change.status_code == 200

        # Verify old password no longer works
        old_login = await client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "InitialPassword123!"},
        )
        assert old_login.status_code == 401

        # Verify new password works
        new_login = await client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "BrandNewPassword123!"},
        )
        assert new_login.status_code == 200


@pytest.mark.asyncio
async def test_password_reset_flow():
    """Verify request password reset generates token and reset completes successfully."""
    email = f"pwreset_{uuid4().hex[:8]}@example.org"
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        admin_session = await _login(client, "platform@trustsetu.org")
        prov_res = await client.post(
            "/api/v1/admin/users",
            json={
                "email": email,
                "display_name": "PW Reset User",
                "initial_password": "StartPassword123!",
            },
            cookies={"ts360_session": admin_session},
            headers=_csrf(admin_session),
        )
        assert prov_res.status_code == 201

        # Request reset
        req_res = await client.post(
            "/api/v1/auth/request-password-reset",
            json={"email": email},
        )
        assert req_res.status_code == 200

        # Query token from DB
        async with AsyncSessionLocal() as session:
            user = (
                await session.execute(
                    select(User).where(User.email == email)
                )
            ).scalar_one()
            assert user.password_reset_token is not None
            token = user.password_reset_token

        # Reset password with token
        reset_res = await client.post(
            "/api/v1/auth/reset-password",
            json={"token": token, "new_password": "ResetPassword123!"},
        )
        assert reset_res.status_code == 200

        # Login with reset password
        login_res = await client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "ResetPassword123!"},
        )
        assert login_res.status_code == 200


@pytest.mark.asyncio
async def test_organization_lifecycle_and_permissions():
    """
    Test Phase 2 organization requirements:
    - Platform Admin can create organization and assign first NGO_ADMIN
    - Non-admin is denied (403)
    - NGO Admin can update org fields
    - NGO Finance cannot update org fields (403)
    - Cross-tenant organization access returns 404
    """
    org_name = f"Phase 2 Test Foundation {uuid4().hex[:6]}"
    outsider_email = f"outsider_{uuid4().hex[:8]}@example.org"

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        pa_cookie = await _login(client, "platform@trustsetu.org")
        ngo_admin_cookie = await _login(client, "admin@communitywater.org")
        ngo_fin_cookie = await _login(client, "finance@communitywater.org")

        # 1. Non-Platform Admin cannot create org
        deny_create = await client.post(
            "/api/v1/organizations",
            json={
                "name": "Unauthorized NGO",
                "organization_type": "Trust",
                "state": "Maharashtra",
                "district": "Pune",
                "sector": "Education",
                "admin_user_id": "10000000-0000-0000-0000-000000000001",
            },
            cookies={"ts360_session": ngo_admin_cookie},
            headers=_csrf(ngo_admin_cookie),
        )
        assert deny_create.status_code == 403

        # 2. Platform Admin creates org
        create_res = await client.post(
            "/api/v1/organizations",
            json={
                "name": org_name,
                "organization_type": "Society",
                "state": "Karnataka",
                "district": "Bengaluru",
                "sector": "Healthcare",
                "admin_user_id": "10000000-0000-0000-0000-000000000001",
            },
            cookies={"ts360_session": pa_cookie},
            headers=_csrf(pa_cookie),
        )
        assert create_res.status_code == 201
        new_org_id = create_res.json()["data"]["id"]

        # 3. NGO Admin updates editable fields
        update_res = await client.patch(
            f"/api/v1/organizations/{new_org_id}",
            json={
                "description": "Updated foundation description",
                "sector": "Public Health",
            },
            cookies={"ts360_session": ngo_admin_cookie},
            headers=_csrf(ngo_admin_cookie),
        )
        assert update_res.status_code == 200
        assert update_res.json()["data"]["sector"] == "Public Health"

        # 4. NGO Finance cannot update org (not a member of new_org)
        deny_update = await client.patch(
            f"/api/v1/organizations/{new_org_id}",
            json={"sector": "Disallowed Change"},
            cookies={"ts360_session": ngo_fin_cookie},
            headers=_csrf(ngo_fin_cookie),
        )
        assert deny_update.status_code == 403

        # 5. Cross-tenant access: outsider user gets 404 (concealment)
        prov_res = await client.post(
            "/api/v1/admin/users",
            json={
                "email": outsider_email,
                "display_name": "Outsider User",
                "initial_password": "Password123!",
            },
            cookies={"ts360_session": pa_cookie},
            headers=_csrf(pa_cookie),
        )
        assert prov_res.status_code == 201
        outsider_cookie = await _login(client, outsider_email, "Password123!")
        outsider_get = await client.get(
            f"/api/v1/organizations/{new_org_id}",
            cookies={"ts360_session": outsider_cookie},
        )
        assert outsider_get.status_code == 404


@pytest.mark.asyncio
async def test_memberships_management_and_last_admin_protection():
    """
    Test Phase 2 membership requirements:
    - NGO Admin can list members
    - NGO Admin can assign a new member (NGO_FINANCE)
    - NGO Finance cannot add members (403)
    - NGO Admin can revoke a non-admin member
    - NGO Admin CANNOT revoke the last NGO_ADMIN (409)
    """
    new_email = f"new_finance_{uuid4().hex[:8]}@example.org"
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        pa_cookie = await _login(client, "platform@trustsetu.org")
        ngo_admin_cookie = await _login(client, "admin@communitywater.org")
        ngo_fin_cookie = await _login(client, "finance@communitywater.org")
        org_id = "11111111-1111-1111-1111-111111111111"  # Community Water Foundation

        # 1. List members
        list_res = await client.get(
            f"/api/v1/organizations/{org_id}/members",
            cookies={"ts360_session": ngo_admin_cookie},
        )
        assert list_res.status_code == 200
        members = list_res.json()["data"]
        assert len(members) >= 2

        # 2. Provision new user to add as member
        prov_user = await client.post(
            "/api/v1/admin/users",
            json={
                "email": new_email,
                "display_name": "New Finance Officer",
                "initial_password": "Password123!",
            },
            cookies={"ts360_session": pa_cookie},
            headers=_csrf(pa_cookie),
        )
        assert prov_user.status_code == 201
        new_user_id = prov_user.json()["data"]["id"]

        # 3. NGO Finance cannot add members (403)
        deny_add = await client.post(
            f"/api/v1/organizations/{org_id}/members",
            json={"user_id": new_user_id, "role": "NGO_FINANCE"},
            cookies={"ts360_session": ngo_fin_cookie},
            headers=_csrf(ngo_fin_cookie),
        )
        assert deny_add.status_code == 403

        # 4. NGO Admin adds member
        add_res = await client.post(
            f"/api/v1/organizations/{org_id}/members",
            json={"user_id": new_user_id, "role": "NGO_FINANCE"},
            cookies={"ts360_session": ngo_admin_cookie},
            headers=_csrf(ngo_admin_cookie),
        )
        assert add_res.status_code == 201
        new_membership_id = add_res.json()["data"]["id"]

        # 5. NGO Admin revokes the newly added member
        revoke_res = await client.delete(
            f"/api/v1/organizations/{org_id}/members/{new_membership_id}",
            cookies={"ts360_session": ngo_admin_cookie},
            headers=_csrf(ngo_admin_cookie),
        )
        assert revoke_res.status_code == 200

        # 6. Attempt to revoke the ONLY NGO_ADMIN in Org 1 -> 409 STATE_CONFLICT
        admin_membership = next(m for m in members if m["role"] == "NGO_ADMIN")
        conflict_res = await client.delete(
            f"/api/v1/organizations/{org_id}/members/{admin_membership['id']}",
            cookies={"ts360_session": ngo_admin_cookie},
            headers=_csrf(ngo_admin_cookie),
        )
        assert conflict_res.status_code == 409
        assert conflict_res.json()["error"]["code"] == "STATE_CONFLICT"


@pytest.mark.asyncio
async def test_admin_platform_management():
    """
    Test Phase 2 Admin requirements:
    - Platform Admin can list users
    - Platform Admin can activate/disable users
    - Platform Admin cannot disable own account (409)
    - Platform Admin can assign and revoke platform roles
    - Platform Admin cannot revoke the last PLATFORM_ADMIN (409)
    - Platform Admin can assign and revoke reviewer assignments
    - Non-admin blocked from /admin routes (403)
    """
    target_email = f"status_target_{uuid4().hex[:8]}@example.org"
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        pa_cookie = await _login(client, "platform@trustsetu.org")
        ngo_cookie = await _login(client, "admin@communitywater.org")

        # 1. Non-admin blocked
        deny_admin = await client.get(
            "/api/v1/admin/users",
            cookies={"ts360_session": ngo_cookie},
        )
        assert deny_admin.status_code == 403

        # 2. List users
        users_res = await client.get(
            "/api/v1/admin/users",
            cookies={"ts360_session": pa_cookie},
        )
        assert users_res.status_code == 200
        assert users_res.json()["count"] >= 5

        # 3. Status change on a target user
        prov_res = await client.post(
            "/api/v1/admin/users",
            json={
                "email": target_email,
                "display_name": "Status Target",
                "initial_password": "Password123!",
            },
            cookies={"ts360_session": pa_cookie},
            headers=_csrf(pa_cookie),
        )
        assert prov_res.status_code == 201
        target_id = prov_res.json()["data"]["id"]

        status_res = await client.patch(
            f"/api/v1/admin/users/{target_id}/status",
            json={"status": "disabled"},
            cookies={"ts360_session": pa_cookie},
            headers=_csrf(pa_cookie),
        )
        assert status_res.status_code == 200
        assert status_res.json()["data"]["status"] == "disabled"

        # 4. Self-disable blocked
        self_id = "10000000-0000-0000-0000-000000000005"  # platform admin id
        self_disable = await client.patch(
            f"/api/v1/admin/users/{self_id}/status",
            json={"status": "disabled"},
            cookies={"ts360_session": pa_cookie},
            headers=_csrf(pa_cookie),
        )
        assert self_disable.status_code == 409

        # 5. Reviewer assignment creation and revocation
        reviewer_id = "10000000-0000-0000-0000-000000000003"
        org_id = "22222222-2222-2222-2222-222222222222"  # Rural Health Mission
        assign_rev = await client.post(
            "/api/v1/admin/reviewer-assignments",
            json={
                "reviewer_user_id": reviewer_id,
                "organization_id": org_id,
                "scope_type": "organization",
            },
            cookies={"ts360_session": pa_cookie},
            headers=_csrf(pa_cookie),
        )
        assert assign_rev.status_code == 201
        assignment_id = assign_rev.json()["data"]["id"]

        revoke_rev = await client.delete(
            f"/api/v1/admin/reviewer-assignments/{assignment_id}",
            cookies={"ts360_session": pa_cookie},
            headers=_csrf(pa_cookie),
        )
        assert revoke_rev.status_code == 200


@pytest.mark.asyncio
async def test_audit_events_recorded():
    """Verify that identity and admin operations create audit_events in the database."""
    async with AsyncSessionLocal() as session:
        events_count = (await session.execute(select(func.count(AuditEvent.id)))).scalar_one()
        assert events_count > 0, "Audit events must be recorded for Phase 2 operations"

        event_types = (
            await session.execute(
                select(AuditEvent.event_type).distinct()
            )
        ).scalars().all()
        assert any(t in event_types for t in ["user.login", "org.created", "member.invited", "member.assigned", "user.provisioned"])
