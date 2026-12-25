# FleetPilot

**FleetPilot** is a multi-tenant GPS Fleet Management & Intelligence Platform built for businesses to manage fleets, drivers, and operations with strict tenant isolation.

> **Stage 1 Scope**: Monorepo foundation, Docker infrastructure (PostgreSQL, Redis, FastAPI, Next.js, Nginx), authentication (Argon2id + short-lived JWT + rotating refresh tokens), multi-tenant organization onboarding, role-based access control (RBAC), audit logging, and web + mobile authentication shells. Traccar GPS engine integration is intentionally deferred to Stage 2+.

---

## Repository Structure

```text
fleetpilot/
├── apps/
│   ├── web/                # Next.js 15 (App Router, TypeScript, Tailwind CSS)
│   └── mobile/             # Expo 53 (React Native, TypeScript, Expo Router, SecureStore)
├── backend/
│   └── api/                # FastAPI, SQLAlchemy 2.x (asyncpg), Alembic, Redis, pytest
├── packages/
│   └── shared/             # Shared TypeScript domain types and role definitions
├── infrastructure/
│   ├── docker/             # Lightweight Dockerfiles for API and Web
│   ├── nginx/              # Reverse proxy configuration
│   └── traccar/            # Placeholder note for future independent Traccar service
├── docs/
│   ├── architecture/       # System architecture and database schema
│   ├── api/                # API endpoint documentation
│   ├── security/           # Authentication and multi-tenancy security architecture
│   └── development/        # Local setup (Windows-friendly) and testing guides
├── scripts/                # Windows PowerShell helper scripts
├── docker-compose.yml
├── .env.example
├── package.json
└── pnpm-workspace.yaml
```

---

## Quick Start (Windows PowerShell)

### 1. Configure Environment

```powershell
Copy-Item .env.example .env
```

> If port `8000` is already occupied on your machine, set `API_PORT=8010`, `NEXT_PUBLIC_API_URL=http://localhost:8010`, and `EXPO_PUBLIC_API_URL=http://10.0.2.2:8010` in `.env`.

### 2. Start PostgreSQL, Redis, and FastAPI via Docker Compose

```powershell
docker compose up -d --build postgres redis api
```

Verify health:

```powershell
Invoke-RestMethod http://localhost:8000/health
```

### 3. Run Database Migrations

```powershell
Set-Location backend\api
uv sync --all-groups
.\.venv\Scripts\python.exe -m alembic upgrade head
```

### 4. Start the Web Application

```powershell
pnpm install
pnpm dev:web
```

Open `http://localhost:3000`.

### 5. Start the Mobile Application (Expo)

```powershell
pnpm dev:mobile
```

Press `a` to launch on an Android emulator (uses `EXPO_PUBLIC_API_URL`, defaulting to `http://10.0.2.2:8000`).

---

## Documentation

- [System Architecture](docs/architecture/system-architecture.md)
- [Database Schema](docs/architecture/database-schema.md)
- [Authentication API Reference](docs/api/authentication.md)
- [Authentication Security Design](docs/security/authentication.md)
- [Multi-Tenancy & PostgreSQL RLS](docs/security/multi-tenancy.md)
- [Traccar Integration](docs/integrations/traccar.md)
- [Fleet & Vehicle Management](docs/fleet/vehicle-management.md)
- [Live GPS Tracking](docs/tracking/live-tracking.md)
- [Position Data Strategy](docs/tracking/position-data.md)
- [Trip Detection & Playback](docs/tracking/trip-detection.md)
- [Geofencing](docs/tracking/geofencing.md)
- [Operational Alerts](docs/alerts/alert-system.md)
- [Local Setup Guide (Windows)](docs/development/local-setup.md)
- [Testing Guide](docs/development/testing.md)
