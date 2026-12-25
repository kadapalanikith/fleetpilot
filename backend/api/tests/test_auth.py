from datetime import UTC, datetime, timedelta

import jwt
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import hash_refresh_token
from app.models.audit_log import AuditLog
from app.models.enums import AccountStatus
from app.models.refresh_token import RefreshToken
from app.models.user import User


async def test_register_hashes_password_with_argon2id_and_issues_tokens(
    client: AsyncClient,
    db_session: AsyncSession,
    strong_password: str,
) -> None:
    response = await client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Alex Rivera",
            "email": "Alex.Rivera@AcmeFleet.com",
            "phone_number": "+15550101234",
            "password": strong_password,
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["token_type"] == "bearer"
    assert data["access_token"]
    assert data["refresh_token"]
    assert data["user"]["email"] == "alex.rivera@acmefleet.com"
    assert "password_hash" not in data["user"]

    # Cookies set for web clients
    set_cookie = response.headers.get_list("set-cookie")
    assert any("fp_access_token=" in c and "httponly" in c.lower() for c in set_cookie)
    assert any("fp_refresh_token=" in c and "httponly" in c.lower() for c in set_cookie)

    # Verify Argon2id hash stored in DB (never plaintext)
    result = await db_session.execute(select(User).where(User.email == "alex.rivera@acmefleet.com"))
    user = result.scalar_one()
    assert user.password_hash.startswith("$argon2id$")
    assert strong_password not in user.password_hash

    # Verify raw refresh token is never stored in DB (only SHA-256 hash)
    rt_result = await db_session.execute(
        select(RefreshToken).where(RefreshToken.user_id == user.id)
    )
    rt = rt_result.scalar_one()
    assert rt.token_hash == hash_refresh_token(data["refresh_token"])
    assert rt.token_hash != data["refresh_token"]


async def test_register_rejects_weak_password_and_duplicate_email(
    client: AsyncClient,
    strong_password: str,
) -> None:
    weak = await client.post(
        "/api/v1/auth/register",
        json={"full_name": "Weak Pass", "email": "weak@example.com", "password": "short"},
    )
    assert weak.status_code == 422

    first = await client.post(
        "/api/v1/auth/register",
        json={"full_name": "First User", "email": "dup@example.com", "password": strong_password},
    )
    assert first.status_code == 201

    dup = await client.post(
        "/api/v1/auth/register",
        json={"full_name": "Second User", "email": "DUP@example.com", "password": strong_password},
    )
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "email_exists"


async def test_login_valid_and_invalid_credentials_and_suspended_account(
    client: AsyncClient,
    db_session: AsyncSession,
    strong_password: str,
) -> None:
    await client.post(
        "/api/v1/auth/register",
        json={"full_name": "Sam Driver", "email": "sam@example.com", "password": strong_password},
    )

    ok = await client.post(
        "/api/v1/auth/login",
        json={"email": "sam@example.com", "password": strong_password},
    )
    assert ok.status_code == 200
    assert ok.json()["access_token"]

    bad_pw = await client.post(
        "/api/v1/auth/login",
        json={"email": "sam@example.com", "password": "WrongPassword123!"},
    )
    no_user = await client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@example.com", "password": strong_password},
    )
    # Generic error messages prevent account enumeration
    assert bad_pw.status_code == 401
    assert no_user.status_code == 401
    assert bad_pw.json()["error"]["message"] == no_user.json()["error"]["message"]

    # Suspend account and verify login is blocked
    user = (
        await db_session.execute(select(User).where(User.email == "sam@example.com"))
    ).scalar_one()
    user.status = AccountStatus.SUSPENDED
    await db_session.commit()

    suspended = await client.post(
        "/api/v1/auth/login",
        json={"email": "sam@example.com", "password": strong_password},
    )
    assert suspended.status_code == 403
    assert suspended.json()["error"]["code"] == "account_inactive"


async def test_refresh_rotation_and_reuse_detection_revokes_family(
    client: AsyncClient,
    strong_password: str,
) -> None:
    reg = await client.post(
        "/api/v1/auth/register",
        json={"full_name": "Rotator", "email": "rotate@example.com", "password": strong_password},
    )
    refresh_1 = reg.json()["refresh_token"]

    # Rotate once
    ref = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_1})
    assert ref.status_code == 200
    refresh_2 = ref.json()["refresh_token"]
    assert refresh_2 != refresh_1

    # Replay old refresh_1 -> must fail AND revoke the entire family including refresh_2
    replay = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_1})
    assert replay.status_code == 401
    assert replay.json()["error"]["code"] == "refresh_token_revoked"

    # refresh_2 must now also be rejected because the family was compromised
    after_compromise = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_2})
    assert after_compromise.status_code == 401


async def test_logout_revokes_refresh_token_and_audit_logs_contain_no_secrets(
    client: AsyncClient,
    db_session: AsyncSession,
    strong_password: str,
) -> None:
    reg = await client.post(
        "/api/v1/auth/register",
        json={"full_name": "Logger", "email": "logout@example.com", "password": strong_password},
    )
    access_token = reg.json()["access_token"]
    refresh_token = reg.json()["refresh_token"]

    res = await client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": f"Bearer {access_token}"},
        json={"refresh_token": refresh_token},
    )
    assert res.status_code == 200

    # Refresh token can no longer be used
    ref = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
    assert ref.status_code == 401

    # Verify audit logs were recorded and contain no sensitive tokens/passwords
    logs = (await db_session.execute(select(AuditLog))).scalars().all()
    actions = {log.action for log in logs}
    assert "auth.register" in actions
    assert "auth.logout" in actions
    for log in logs:
        serialized = str(log.metadata_json)
        assert strong_password not in serialized
        assert access_token not in serialized
        assert refresh_token not in serialized


async def test_unauthorized_and_expired_token_rejected(client: AsyncClient) -> None:
    no_auth = await client.get("/api/v1/auth/me")
    assert no_auth.status_code == 401

    bad_auth = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer not-a-valid-jwt"},
    )
    assert bad_auth.status_code == 401

    settings = get_settings()
    expired_token = jwt.encode(
        {
            "sub": "00000000-0000-0000-0000-000000000001",
            "type": "access",
            "iat": int((datetime.now(UTC) - timedelta(hours=2)).timestamp()),
            "exp": int((datetime.now(UTC) - timedelta(hours=1)).timestamp()),
        },
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )
    expired = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert expired.status_code == 401
