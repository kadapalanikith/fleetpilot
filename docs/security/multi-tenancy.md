# Multi-Tenancy & Tenant Isolation Architecture

## Core Isolation Model

FleetPilot uses a shared-database, shared-schema multi-tenant model with **strict backend-enforced tenant authorization** and **tenant-scoped data access**.

### 1. Explicit Tenant Context Verification
- Every organization-scoped endpoint requires `organization_id` in the path and resolves a `TenantContext` via `app/api/dependencies.py::get_tenant_context`.
- The backend **never trusts** a client-supplied tenant ID on its own: it queries `organization_memberships` for `(current_user.id, organization_id)` and requires both:
  - `membership.status == 'active'`
  - `organization.status == 'active'`
- Non-members receive `403 tenant_access_denied`.

### 2. Centralized Role-Based Access Control (RBAC)
Permissions are defined centrally in `app/core/permissions.py`:

| Role | Permissions |
|---|---|
| `platform_super_admin` | All permissions (`org:read`, `org:update`, `members:read`, `members:manage`, `audit:read`, `platform:admin`) |
| `org_admin` | `org:read`, `org:update`, `members:read`, `members:manage`, `audit:read` |
| `fleet_manager` | `org:read`, `members:read` |
| `driver` | `org:read` |

Route handlers declare permissions via `Depends(require_permission(Permission.<NAME>))` rather than ad-hoc role checks.

### 3. Tenant-Scoped Repository Queries (IDOR Prevention)
- Every query against an organization-owned entity in `OrganizationRepository` requires `organization_id` explicitly (e.g., `get_membership_by_id(organization_id=..., membership_id=...)`).
- Passing a valid `membership_id` belonging to Organization A under Organization B's endpoint returns `404` even for Organization B's admin.

### 4. Evaluation of PostgreSQL Row-Level Security (RLS)
- **Stage 1 Assessment & Decision**:
  - In Stage 1, `users`, `organizations`, and `refresh_tokens` are cross-tenant identity tables (authentication runs before a tenant context is selected, and a single user may belong to multiple organizations). Only `organization_memberships` and `audit_logs` carry `organization_id`.
  - PostgreSQL superusers and table owners bypass RLS by default. Enabling effective RLS requires splitting DB credentials into two roles: a migration/owner role (`fleetpilot`) and a restricted runtime application role (`fleetpilot_app` with `NOSUPERUSER NOBYPASSRLS`), plus setting transaction-local context variables (`SET LOCAL app.current_user_id`, `SET LOCAL app.current_org_id`, `SET LOCAL app.is_super_admin`) on every request session.
  - Because no fleet domain tables (`vehicles`, `devices`, `trips`, `geofences`) exist yet in Stage 1, introducing dual DB roles and session-variable hooks now adds operational complexity without yet protecting fleet telemetry tables.
- **Remaining Risk**: A future developer writing a raw SQL or repository query that omits `.where(Model.organization_id == tenant.organization.id)` would not be stopped at the database engine layer until RLS is enabled.
- **Recommended Stage 2 Implementation Blueprint**:
  1. Provision a dedicated `fleetpilot_app` role (`NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS`) with `SELECT, INSERT, UPDATE, DELETE` grants on application tables, while keeping `fleetpilot` exclusively for Alembic migrations (`MIGRATION_DATABASE_URL`).
  2. In `get_tenant_context`, execute `SET LOCAL app.current_org_id = :org_id` and `SET LOCAL app.is_super_admin = :is_sa` inside the request transaction.
  3. Enable `ALTER TABLE <tenant_table> ENABLE ROW LEVEL SECURITY; ALTER TABLE <tenant_table> FORCE ROW LEVEL SECURITY;` with policies requiring `organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid OR current_setting('app.is_super_admin', true) = 'true'` on every fleet domain table (`vehicles`, `drivers`, `devices`, `trips`, `geofences`, `alerts`, and `audit_logs`).
