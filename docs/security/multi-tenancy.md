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
- **Stage 1 Decision**: Application-layer `TenantContext` + tenant-scoped repositories + composite unique/FK constraints are the primary enforcement mechanism, verified by cross-tenant HTTP integration tests.
- **Future Defense-in-Depth**: PostgreSQL RLS (`CREATE POLICY ... USING (organization_id = current_setting('app.current_org_id')::uuid)`) fits well as a Stage 2+ defense-in-depth layer once vehicle, device, and trip tables are introduced, using a non-superuser application DB role and `SET LOCAL app.current_org_id` per transaction inside `get_tenant_context`.
