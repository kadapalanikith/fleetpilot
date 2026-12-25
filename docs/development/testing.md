# Testing Guide

## Backend Tests (pytest + PostgreSQL + Redis)

Ensure PostgreSQL and Redis are running (`docker compose up -d postgres redis`) and create the isolated test database once:

```powershell
docker exec fleetpilot-postgres psql -U fleetpilot -d postgres -c "CREATE DATABASE fleetpilot_test;"
```

Run the backend test suite and linter:

```powershell
Set-Location backend\api
.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\python.exe -m ruff check app migrations tests
```

### What Backend Tests Verify
1. `tests/test_health.py` — `/health` status and dependency reporting without leaking secrets.
2. `tests/test_auth.py` — Registration, Argon2id password hashing, weak password & duplicate email rejection, login & generic error messages, suspended account blocking, refresh token rotation & reuse detection (revoking token family), logout revocation, audit log hygiene, and invalid/expired JWT rejection.
3. `tests/test_tenancy_and_rbac.py` — Organization onboarding, multi-organization membership, RBAC enforcement across `org_admin`, `fleet_manager`, `driver`, and `platform_super_admin`, and **live HTTP cross-tenant isolation & IDOR tests** between Organization A and Organization B.
4. `tests/test_db_constraints.py` — Direct PostgreSQL unique constraint enforcement on `users.email`, `organizations.slug`, and `organization_memberships(user_id, organization_id)`.

### Migration Cycle Test

```powershell
Set-Location backend\api
$env:DATABASE_URL="postgresql+asyncpg://fleetpilot:fleetpilot_dev_password@localhost:5432/fleetpilot_test"
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m alembic downgrade base
.\.venv\Scripts\python.exe -m alembic upgrade head
```

## Frontend & Shared Package Checks

From repository root:

```powershell
pnpm typecheck
pnpm lint
pnpm build:web
```
