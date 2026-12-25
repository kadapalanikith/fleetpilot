# FleetPilot System Architecture (Stage 1)

## High-Level Architecture

FleetPilot is structured as a modular monorepo with strict separation between client applications, backend business logic, shared type contracts, and infrastructure configuration.

```text
[Next.js Web App]  ──(HttpOnly Cookies / HTTPS)──┐
                                                  ├──► [Nginx (optional)] ──► [FastAPI API (/api/v1)]
[Expo Mobile App]  ──(Bearer JWT + SecureStore)──┘                                 │         │
                                                                                   ▼         ▼
                                                                             [PostgreSQL] [Redis]
```

## Architectural Boundaries

1. **Product Ownership**: FleetPilot owns its user accounts, multi-tenant organizations, memberships, RBAC permissions, audit logs, web dashboard, and mobile app.
2. **Future GPS Tracking Engine (Traccar)**: Traccar will be deployed as an independent service in Stage 2+. FleetPilot does not clone Traccar or reimplement GPS protocol parsing.
3. **Backend Layering (`backend/api/app`)**:
   - `api/` — Thin FastAPI route handlers and centralized auth/tenant dependencies (`dependencies.py`).
   - `services/` — Business logic (`AuthService`, `OrganizationService`, `AuditService`).
   - `repositories/` — Data access with explicit `organization_id` tenant scoping (`OrganizationRepository`).
   - `models/` — SQLAlchemy 2.x ORM models with UUID primary keys, enums, indexes, and relational constraints.
   - `schemas/` — Pydantic v2 input validation and typed response contracts.
   - `core/` — Configuration, database engine lifecycle, Redis lifecycle, Argon2id/JWT security, centralized RBAC permissions, rate limiting, structured JSON logging, and centralized exception handling.
   - `middleware/` — Request ID propagation and safe HTTP access logging.

## Key Technical Decisions

- **SQLAlchemy 2.x + `asyncpg`**: Fully asynchronous database access with connection pooling (`pool_pre_ping=True`) and Alembic async migrations.
- **Redis**: Configured for auth rate limiting in Stage 1 and ready for caching, background jobs, and real-time event fan-out in later stages.
- **Dual-Client Auth Transport**: Web uses `HttpOnly` cookies (never `localStorage`) with `credentials: "include"`; mobile uses `expo-secure-store` with `Authorization: Bearer` tokens and explicit refresh-token rotation.
- **Windows-Friendly Next.js Config**: `output: "standalone"` is enabled via `NEXT_OUTPUT_STANDALONE=true` inside Docker builds so native Windows builds do not fail on symlink permissions.
