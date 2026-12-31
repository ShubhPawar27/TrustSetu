import asyncio
import sys

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from sqlalchemy import text
from trustsetu.core.database import engine

async def cleanup():
    async with engine.begin() as conn:
        # Delete audit events for test orgs and users
        await conn.execute(text("DELETE FROM audit_events WHERE actor_user_id IN (SELECT id FROM users WHERE email LIKE '%@example.org') OR organization_id IN (SELECT id FROM organizations WHERE name LIKE 'Phase 2 Test%')"))
        # Delete memberships for test orgs
        await conn.execute(text("DELETE FROM organization_memberships WHERE organization_id IN (SELECT id FROM organizations WHERE name LIKE 'Phase 2 Test%')"))
        # Delete test memberships by user
        await conn.execute(text("DELETE FROM organization_memberships WHERE user_id IN (SELECT id FROM users WHERE email LIKE '%@example.org')"))
        # Delete test reviewer assignments
        await conn.execute(text("DELETE FROM reviewer_assignments WHERE reviewer_user_id IN (SELECT id FROM users WHERE email LIKE '%@example.org') OR organization_id IN (SELECT id FROM organizations WHERE name LIKE 'Phase 2 Test%')"))
        # Delete test orgs
        await conn.execute(text("DELETE FROM organizations WHERE name LIKE 'Phase 2 Test%'"))
        # Delete test platform roles
        await conn.execute(text("DELETE FROM platform_roles WHERE user_id IN (SELECT id FROM users WHERE email LIKE '%@example.org')"))
        # Delete test users
        await conn.execute(text("DELETE FROM users WHERE email LIKE '%@example.org'"))
    print("Cleanup complete")

if __name__ == "__main__":
    asyncio.run(cleanup())
