# Local Development Setup (Windows-Friendly)

## Prerequisites

- **Docker Desktop** (running with WSL2 backend)
- **Node.js** 20+ and **pnpm** 9+
- **Python** 3.12+ and **uv**
- **Git**

## 1. Environment Variables

Copy `.env.example` to `.env`:

```powershell
Copy-Item .env.example .env
```

Key variables:
- `DATABASE_URL` — Async PostgreSQL connection string (`postgresql+asyncpg://...`)
- `REDIS_URL` — Redis connection string (`redis://localhost:6379/0`)
- `API_PORT` — Host port mapped to FastAPI container (default `8000`; change if port `8000` is in use)
- `JWT_SECRET_KEY` — Signing key (minimum 32 chars; replace in non-dev environments)
- `COOKIE_SECURE` — `false` for local HTTP, `true` in production HTTPS
- `NEXT_PUBLIC_API_URL` — Backend URL for Next.js web app
- `EXPO_PUBLIC_API_URL` — Backend URL for Expo mobile app (`http://10.0.2.2:<API_PORT>` for Android emulator)

## 2. Start Core Infrastructure (Docker Compose)

```powershell
docker compose up -d --build postgres redis api
docker compose ps
```

Optional profiles:
- Full stack including containerized Web: `docker compose --profile full up -d --build`
- With Nginx reverse proxy on port `8080`: `docker compose --profile full --profile proxy up -d --build`

## 3. Backend Local Development & Migrations

```powershell
Set-Location backend\api
uv sync --all-groups
```

> **Windows Application Control Note**: If your Windows policy blocks `.venv\Scripts\*.exe` shims, invoke tools via `.\.venv\Scripts\python.exe -m <module>` (this always works).

Run migrations:

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
```

Create a new migration after changing models:

```powershell
.\.venv\Scripts\python.exe -m alembic revision --autogenerate -m "describe_change"
```

Run FastAPI locally with hot reload (stop the Docker `api` container first or pick another port):

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

## 4. Web & Mobile Development

From repository root:

```powershell
pnpm install
pnpm dev:web      # http://localhost:3000
pnpm dev:mobile   # Expo Dev Server (Android emulator / Expo Go)
```

> **Note on iOS**: Expo Router and React Native code are kept iOS-compatible (`bundleIdentifier: com.fleetpilot.app`), but iOS native builds require macOS/Xcode or EAS Build and are not verified on Windows.
