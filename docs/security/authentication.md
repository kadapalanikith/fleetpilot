# Authentication Security Design

## Password Security
- **Algorithm**: Argon2id via `argon2-cffi` (`time_cost=3`, `memory_cost=65536` KiB, `parallelism=2`, `hash_len=32`, `salt_len=16`).
- **Validation**: Minimum 10 characters, maximum 128 characters, requiring at least one uppercase letter, one lowercase letter, and one digit.
- **Automatic Rehash**: On successful login, `check_needs_rehash` upgrades older hashes transparently if parameters are strengthened.
- **No Plaintext Storage**: Plaintext passwords are never stored or logged.

## Token Architecture
- **Access Tokens**: Short-lived signed JWTs (`ACCESS_TOKEN_EXPIRE_MINUTES=15`) containing `sub`, `jti`, `type="access"`, `iat`, and `exp`.
- **Refresh Tokens**: Cryptographically random opaque tokens (`secrets.token_urlsafe(48)`). Only their SHA-256 hex hash is persisted in `refresh_tokens.token_hash`.
- **Rotation & Reuse Detection**:
  - Every `POST /api/v1/auth/refresh` issues a new refresh token in the same `token_family_id`, marks the previous token revoked (`revoked_at`, `replaced_by_id`), and rotates cookies.
  - If a previously revoked refresh token is replayed, the entire `token_family_id` is immediately revoked and an `auth.refresh_reuse_detected` audit event is recorded.

## Client Token Storage
- **Web (`apps/web`)**: Uses `HttpOnly` cookies (`fp_access_token` scoped to `/`, `fp_refresh_token` scoped to `/api/v1/auth`) with `SameSite=Lax` and configurable `Secure` flag (`COOKIE_SECURE=true` in HTTPS environments). Zero tokens are written to `localStorage`.
- **Mobile (`apps/mobile`)**: Stores tokens in `expo-secure-store` (Android Keystore / iOS Keychain) and sends `Authorization: Bearer <access_token>`.

## Abuse Prevention & Auditing
- **Rate Limiting**: Redis-backed fixed-window rate limiter on `/auth/register`, `/auth/login`, and `/auth/refresh` (default 15 requests / 60s per client IP).
- **Generic Login Errors**: Invalid email and invalid password return identical `401 Invalid email or password` responses to reduce account enumeration.
- **Audit Logging**: Records `auth.register`, `auth.login_success`, `auth.login_failed`, `auth.token_refreshed`, `auth.refresh_reuse_detected`, and `auth.logout`. `AuditService` explicitly strips sensitive keys (`password`, `access_token`, `refresh_token`, `secret`).
