# Authentication & Organizations API Reference (`/api/v1`)

Interactive OpenAPI documentation is served at `/docs` and `/redoc` (schema at `/openapi.json`).

## Error Format

All error responses use a consistent envelope:

```json
{
  "error": {
    "code": "invalid_credentials",
    "message": "Invalid email or password"
  }
}
```

## Endpoints

### Health
- `GET /health` — Returns `200` (`healthy`) or `503` (`degraded`) with `database` and `redis` check states.

### Authentication (`/api/v1/auth`)
- `POST /api/v1/auth/register` (`201`) — Register a new user (`full_name`, `email`, `phone_number?`, `password`). Sets HttpOnly cookies and returns `{ access_token, refresh_token, token_type, expires_in, user }`.
- `POST /api/v1/auth/login` (`200`) — Authenticate with `email` and `password`. Sets HttpOnly cookies and returns tokens + user.
- `POST /api/v1/auth/refresh` (`200`) — Rotate refresh token (reads from JSON body `refresh_token` or `fp_refresh_token` cookie). Replaying a revoked token revokes the entire token family.
- `POST /api/v1/auth/logout` (`200`) — Revokes the refresh token family and clears auth cookies.
- `GET /api/v1/auth/me` (`200`) — Returns `{ user, organizations }` for the authenticated user.

### Organizations (`/api/v1/organizations`)
- `POST /api/v1/organizations` (`201`) — Create an organization (`name`, `slug`, `contact_email?`, `contact_phone?`). Assigns creator as `org_admin`.
- `GET /api/v1/organizations` (`200`) — List active organizations the authenticated user belongs to.
- `GET /api/v1/organizations/{organization_id}` (`200`) — Fetch organization details (`org:read`).
- `GET /api/v1/organizations/{organization_id}/members` (`200`) — List organization members (`members:read`).
- `POST /api/v1/organizations/{organization_id}/members` (`201`) — Add an existing user by `email` with `role` (`members:manage`).
- `PATCH /api/v1/organizations/{organization_id}/members/{membership_id}` (`200`) — Update a member's `role` or `status` (`members:manage`).
