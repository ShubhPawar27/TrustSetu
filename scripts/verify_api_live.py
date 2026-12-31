"""
Live API and E2E Smoke Verification Script — TrustSetu360 × JANVISHWAS.
Validates live backend endpoints, cookies, headers, and contracts.
"""

import asyncio
import sys

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from httpx import ASGITransport, AsyncClient
from trustsetu.main import app


async def run_live_verification():
    print("=" * 60)
    print("TrustSetu360 x JANVISHWAS - Live Verification Suite")
    print("=" * 60)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://localhost:8000") as client:
        # 1. Health check
        res = await client.get("/health")
        assert res.status_code == 200, f"Health check failed: {res.status_code}"
        assert res.json() == {"status": "ok", "service": "trustsetu-api"}
        print("[PASS] 1. GET /health -> 200 OK")

        # 2. OpenAPI JSON
        res = await client.get("/api/v1/openapi.json")
        assert res.status_code == 200, f"OpenAPI schema failed: {res.status_code}"
        openapi = res.json()
        assert openapi["info"]["title"] == "TrustSetu360 × JANVISHWAS API"
        assert "/api/v1/auth/login" in openapi["paths"]
        assert "/api/v1/public/ngos" in openapi["paths"]
        print(f"[PASS] 2. GET /api/v1/openapi.json -> 200 OK ({len(openapi['paths'])} paths documented)")

        # 3. Successful Login
        res = await client.post(
            "/api/v1/auth/login",
            json={"email": "admin@communitywater.org", "password": "DemoPassword123!"},
        )
        assert res.status_code == 200, f"Login failed: {res.status_code}"
        data = res.json()["data"]
        assert data["email"] == "admin@communitywater.org"
        assert "ts360_session" in res.cookies
        session_cookie = res.cookies["ts360_session"]
        csrf_token = res.headers.get("x-csrf-token")
        assert csrf_token is not None and len(csrf_token) > 20
        request_id = res.headers.get("x-request-id")
        assert request_id is not None
        print(f"[PASS] 3. POST /api/v1/auth/login -> 200 OK (session cookie set, CSRF token issued, request_id: {request_id})")

        # 4. Authenticated /auth/me with session cookie
        res = await client.get(
            "/api/v1/auth/me",
            cookies={"ts360_session": session_cookie},
        )
        assert res.status_code == 200, f"/auth/me failed: {res.status_code}"
        me_data = res.json()["data"]
        assert me_data["display_name"] == "Ananya Sharma (NGO Admin)"
        print(f"[PASS] 4. GET /api/v1/auth/me -> 200 OK (Resolved user: {me_data['display_name']})")

        # 5. Invalid credentials rejection
        res = await client.post(
            "/api/v1/auth/login",
            json={"email": "admin@communitywater.org", "password": "WrongPassword!"},
        )
        assert res.status_code == 401
        err = res.json()["error"]
        assert err["code"] == "INVALID_CREDENTIALS"
        print(f"[PASS] 5. POST /api/v1/auth/login (bad password) -> 401 Unauthorized ({err['code']})")

        # 6. Logout lifecycle
        res = await client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf_token})
        assert res.status_code == 204
        client.cookies.clear()
        print("[PASS] 6. POST /api/v1/auth/logout -> 204 No Content")

        # 7. Unauthenticated access to /auth/me rejected after logout
        res = await client.get("/api/v1/auth/me")
        assert res.status_code == 401
        err = res.json()["error"]
        assert err["code"] == "AUTH_REQUIRED"
        print(f"[PASS] 7. GET /api/v1/auth/me (no cookie) -> 401 Unauthorized ({err['code']})")

        # 8. Public JANVISHWAS Directory
        res = await client.get("/api/v1/public/ngos")
        assert res.status_code == 200
        body = res.json()
        assert body["meta"]["total"] >= 1
        org = body["data"][0]
        assert org["public_name"] == "Community Water Access Initiative"
        print(f"[PASS] 8. GET /api/v1/public/ngos -> 200 OK ({body['meta']['total']} published NGO found)")

        # 9. Public JANVISHWAS Org Detail Profile
        org1_id = "11111111-1111-1111-1111-111111111111"
        res = await client.get(f"/api/v1/public/ngos/{org1_id}")
        assert res.status_code == 200
        profile = res.json()["data"]
        assert profile["organization"]["public_name"] == "Community Water Access Initiative"
        assert len(profile["funding"]) >= 2
        assert len(profile["expenditure"]) >= 1
        print(f"[PASS] 9. GET /api/v1/public/ngos/{org1_id} -> 200 OK ({len(profile['funding'])} funding records, {len(profile['expenditure'])} expenditures)")

        # 10. Unpublished Org Profile rejected (privacy guarantee)
        org2_id = "22222222-2222-2222-2222-222222222222"
        res = await client.get(f"/api/v1/public/ngos/{org2_id}")
        assert res.status_code == 404
        assert res.json()["error"]["code"] == "RESOURCE_NOT_FOUND"
        print(f"[PASS] 10. GET /api/v1/public/ngos/{org2_id} (draft only) -> 404 Not Found (privacy intact)")

    print("=" * 60)
    print("ALL 10 LIVE VERIFICATION CHECKS PASSED PERFECTLY!")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(run_live_verification())
