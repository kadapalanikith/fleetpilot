# FleetPilot Stage 1 Windows Setup Helper
$ErrorActionPreference = "Stop"

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created .env from .env.example"
}

Write-Host "Starting PostgreSQL, Redis, and FastAPI via Docker Compose..."
docker compose up -d --build postgres redis api

Write-Host "Installing workspace JS/TS dependencies..."
pnpm install

Write-Host "Syncing Python backend dependencies and applying migrations..."
Push-Location "backend\api"
try {
    uv sync --all-groups
    .\.venv\Scripts\python.exe -m alembic upgrade head
} finally {
    Pop-Location
}

Write-Host "FleetPilot Stage 1 setup complete."
