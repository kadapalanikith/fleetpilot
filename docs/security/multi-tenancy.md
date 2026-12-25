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

### 4. PostgreSQL Row-Level Security (RLS) — Implemented & Verified
- **Restricted Runtime Role**: Application queries connect as `fleetpilot_app` (`NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS`), while Alembic schema migrations run as the table-owner role (`MIGRATION_DATABASE_URL`).
- **Transaction-Scoped Context (`SET LOCAL`)**: `app/core/rls.py::set_rls_context` sets `app.current_org_id`, `app.current_user_id`, and `app.is_super_admin` using `set_config(..., true)` (transaction-local) inside `get_tenant_context`. Values automatically clear on `COMMIT`/`ROLLBACK`, eliminating pooled connection leakage.
- **Forced RLS Policies**: All organization-owned fleet tables (`gps_devices`, and Stage 2 fleet/tracking/trip/geofence/alert tables) enable `ENABLE ROW LEVEL SECURITY` and `FORCE ROW LEVEL SECURITY` with `USING` and `WITH CHECK` policies enforcing `organization_id = NULLIF(current_setting('app.current_org_id', true), '')::uuid` (or explicit platform super admin context).
- **Automated Verification**: `backend/api/tests/test_rls.py` runs directly as `fleetpilot_app` and proves:
  1. `rolsuper = false` and `rolbypassrls = false`.
  2. Empty context returns 0 rows.
  3. Tenant-scoped reads return only the owning organization's rows.
  4. Cross-tenant inserts fail at PostgreSQL with `InsufficientPrivilegeError` (`WITH CHECK` violation).
  5. Subsequent pooled transactions see 0 rows after commit/rollback (no leakage).
