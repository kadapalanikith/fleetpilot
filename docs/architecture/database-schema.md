# FleetPilot Database Schema (Stage 1)

All tables use PostgreSQL native `UUID` primary keys (`uuid.uuid4`) to prevent sequential ID enumeration and timezone-aware `TIMESTAMP WITH TIME ZONE` columns.

## Tables

### `users`
| Column | Type | Constraints |
|---|---|---|
| `id` | `UUID` | Primary Key |
| `full_name` | `VARCHAR(200)` | `NOT NULL` |
| `email` | `VARCHAR(320)` | `NOT NULL`, `UNIQUE`, indexed (normalized lowercase) |
| `phone_number` | `VARCHAR(32)` | Nullable |
| `password_hash` | `TEXT` | `NOT NULL` (Argon2id hash) |
| `status` | `account_status` enum | `NOT NULL`, default `'active'` (`active`, `suspended`, `pending`) |
| `is_platform_super_admin` | `BOOLEAN` | `NOT NULL`, default `false` |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, `server_default=now()` |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL`, `server_default=now()` |

### `organizations`
| Column | Type | Constraints |
|---|---|---|
| `id` | `UUID` | Primary Key |
| `name` | `VARCHAR(200)` | `NOT NULL` |
| `slug` | `VARCHAR(100)` | `NOT NULL`, `UNIQUE`, indexed |
| `contact_email` | `VARCHAR(320)` | Nullable |
| `contact_phone` | `VARCHAR(32)` | Nullable |
| `status` | `organization_status` enum | `NOT NULL`, default `'active'` (`active`, `suspended`, `archived`) |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL` |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL` |

### `organization_memberships`
| Column | Type | Constraints |
|---|---|---|
| `id` | `UUID` | Primary Key |
| `user_id` | `UUID` | `NOT NULL`, FK → `users.id` (`ON DELETE CASCADE`), indexed |
| `organization_id` | `UUID` | `NOT NULL`, FK → `organizations.id` (`ON DELETE CASCADE`), indexed |
| `role` | `organization_role` enum | `NOT NULL` (`org_admin`, `fleet_manager`, `driver`) |
| `status` | `membership_status` enum | `NOT NULL`, default `'active'` (`active`, `invited`, `suspended`) |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL` |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL` |

- **Unique Constraint**: `uq_org_membership_user_org (user_id, organization_id)`
- **Composite Index**: `ix_org_membership_org_role (organization_id, role)`

### `refresh_tokens`
| Column | Type | Constraints |
|---|---|---|
| `id` | `UUID` | Primary Key |
| `user_id` | `UUID` | `NOT NULL`, FK → `users.id` (`ON DELETE CASCADE`), indexed |
| `token_family_id` | `UUID` | `NOT NULL`, indexed (used for reuse detection) |
| `token_hash` | `VARCHAR(64)` | `NOT NULL`, `UNIQUE`, indexed (SHA-256 hex digest) |
| `expires_at` | `TIMESTAMPTZ` | `NOT NULL`, indexed |
| `revoked_at` | `TIMESTAMPTZ` | Nullable |
| `replaced_by_id` | `UUID` | Nullable, FK → `refresh_tokens.id` (`ON DELETE SET NULL`) |
| `user_agent` | `VARCHAR(512)` | Nullable |
| `ip_address` | `VARCHAR(64)` | Nullable |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL` |

### `audit_logs`
| Column | Type | Constraints |
|---|---|---|
| `id` | `UUID` | Primary Key |
| `organization_id` | `UUID` | Nullable, FK → `organizations.id` (`ON DELETE SET NULL`), indexed |
| `actor_user_id` | `UUID` | Nullable, FK → `users.id` (`ON DELETE SET NULL`), indexed |
| `action` | `VARCHAR(100)` | `NOT NULL`, indexed |
| `resource_type` | `VARCHAR(100)` | `NOT NULL` |
| `resource_id` | `VARCHAR(100)` | Nullable |
| `metadata_json` | `JSONB` | `NOT NULL`, default `{}` (sanitized to strip sensitive keys) |
| `ip_address` | `VARCHAR(64)` | Nullable |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, indexed |

## Migrations

Managed with Alembic in `backend/api/migrations/`. Initial revision: `f16558d5e598_initial_auth_and_multitenancy.py` (includes clean `downgrade()` dropping tables and PostgreSQL enum types).
