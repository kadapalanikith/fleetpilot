import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import AuthenticationError, AuthorizationError, ConflictError
from app.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    needs_password_rehash,
    verify_password,
)
from app.models.enums import AccountStatus
from app.models.user import User
from app.repositories.organization_repo import OrganizationRepository
from app.repositories.refresh_token_repo import RefreshTokenRepository
from app.repositories.user_repo import UserRepository
from app.schemas.auth import (
    AuthTokenResponse,
    CurrentUserResponse,
    LoginRequest,
    OrganizationSummaryResponse,
    RegisterRequest,
    UserResponse,
)
from app.services.audit_service import AuditService


class AuthService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._users = UserRepository(db)
        self._tokens = RefreshTokenRepository(db)
        self._orgs = OrganizationRepository(db)
        self._audit = AuditService(db)

    async def register(
        self,
        payload: RegisterRequest,
        *,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> AuthTokenResponse:
        existing = await self._users.get_by_email(payload.email)
        if existing is not None:
            raise ConflictError("An account with this email already exists", code="email_exists")

        password_hash = hash_password(payload.password)
        try:
            user = await self._users.create(
                full_name=payload.full_name,
                email=payload.email,
                phone_number=payload.phone_number,
                password_hash=password_hash,
            )
        except IntegrityError as exc:
            await self._db.rollback()
            raise ConflictError(
                "An account with this email already exists", code="email_exists"
            ) from exc

        await self._audit.record(
            action="auth.register",
            resource_type="user",
            resource_id=str(user.id),
            actor_user_id=user.id,
            metadata={"email": user.email},
            ip_address=ip_address,
        )

        token_response = await self._issue_session_tokens(
            user,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        await self._db.commit()
        return token_response

    async def login(
        self,
        payload: LoginRequest,
        *,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> AuthTokenResponse:
        user = await self._users.get_by_email(payload.email)
        if user is None or not verify_password(payload.password, user.password_hash):
            await self._audit.record(
                action="auth.login_failed",
                resource_type="user",
                resource_id=str(user.id) if user else None,
                actor_user_id=user.id if user else None,
                metadata={"email": payload.email, "reason": "invalid_credentials"},
                ip_address=ip_address,
            )
            await self._db.commit()
            raise AuthenticationError("Invalid email or password", code="invalid_credentials")

        if user.status != AccountStatus.ACTIVE:
            await self._audit.record(
                action="auth.login_failed",
                resource_type="user",
                resource_id=str(user.id),
                actor_user_id=user.id,
                metadata={"reason": f"account_{user.status.value}"},
                ip_address=ip_address,
            )
            await self._db.commit()
            raise AuthorizationError(
                "Account is not active. Please contact support.",
                code="account_inactive",
            )

        if needs_password_rehash(user.password_hash):
            user.password_hash = hash_password(payload.password)

        await self._audit.record(
            action="auth.login_success",
            resource_type="user",
            resource_id=str(user.id),
            actor_user_id=user.id,
            ip_address=ip_address,
        )

        token_response = await self._issue_session_tokens(
            user,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        await self._db.commit()
        return token_response

    async def refresh(
        self,
        raw_refresh_token: str | None,
        *,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> AuthTokenResponse:
        if not raw_refresh_token:
            raise AuthenticationError("Refresh token is required", code="missing_refresh_token")

        token_hash = hash_refresh_token(raw_refresh_token)
        stored = await self._tokens.get_by_hash(token_hash)
        if stored is None:
            raise AuthenticationError("Invalid refresh token", code="invalid_refresh_token")

        now = datetime.now(UTC)

        # Reuse detection: if a previously revoked token is presented, revoke the entire family
        if stored.revoked_at is not None:
            await self._tokens.revoke_family(stored.token_family_id)
            await self._audit.record(
                action="auth.refresh_reuse_detected",
                resource_type="refresh_token",
                resource_id=str(stored.id),
                actor_user_id=stored.user_id,
                metadata={"token_family_id": str(stored.token_family_id)},
                ip_address=ip_address,
            )
            await self._db.commit()
            raise AuthenticationError(
                "Refresh token has been revoked",
                code="refresh_token_revoked",
            )

        if stored.expires_at <= now:
            await self._tokens.revoke_token(stored)
            await self._db.commit()
            raise AuthenticationError("Refresh token has expired", code="refresh_token_expired")

        user = await self._users.get_by_id(stored.user_id)
        if user is None or user.status != AccountStatus.ACTIVE:
            await self._tokens.revoke_family(stored.token_family_id)
            await self._db.commit()
            raise AuthenticationError("Account is unavailable", code="account_inactive")

        token_response, new_token_id = await self._issue_session_tokens_with_id(
            user,
            token_family_id=stored.token_family_id,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        await self._tokens.revoke_token(stored, replaced_by_id=new_token_id)

        await self._audit.record(
            action="auth.token_refreshed",
            resource_type="refresh_token",
            resource_id=str(new_token_id),
            actor_user_id=user.id,
            ip_address=ip_address,
        )
        await self._db.commit()
        return token_response

    async def logout(
        self,
        raw_refresh_token: str | None,
        *,
        actor_user_id: uuid.UUID | None = None,
        ip_address: str | None = None,
    ) -> None:
        if raw_refresh_token:
            token_hash = hash_refresh_token(raw_refresh_token)
            stored = await self._tokens.get_by_hash(token_hash)
            if stored is not None:
                await self._tokens.revoke_family(stored.token_family_id)
                await self._audit.record(
                    action="auth.logout",
                    resource_type="refresh_token",
                    resource_id=str(stored.id),
                    actor_user_id=actor_user_id or stored.user_id,
                    metadata={"token_family_id": str(stored.token_family_id)},
                    ip_address=ip_address,
                )
                await self._db.commit()
                return

        if actor_user_id is not None:
            await self._audit.record(
                action="auth.logout",
                resource_type="user",
                resource_id=str(actor_user_id),
                actor_user_id=actor_user_id,
                ip_address=ip_address,
            )
            await self._db.commit()

    async def get_current_user_profile(self, user: User) -> CurrentUserResponse:
        memberships = await self._orgs.list_memberships_for_user(user_id=user.id)
        organizations = [
            OrganizationSummaryResponse(
                id=m.organization.id,
                name=m.organization.name,
                slug=m.organization.slug,
                status=m.organization.status,
                role=m.role,
                membership_status=m.status,
            )
            for m in memberships
        ]
        return CurrentUserResponse(
            user=UserResponse.model_validate(user),
            organizations=organizations,
        )

    async def _issue_session_tokens(
        self,
        user: User,
        *,
        token_family_id: uuid.UUID | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> AuthTokenResponse:
        response, _ = await self._issue_session_tokens_with_id(
            user,
            token_family_id=token_family_id,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return response

    async def _issue_session_tokens_with_id(
        self,
        user: User,
        *,
        token_family_id: uuid.UUID | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> tuple[AuthTokenResponse, uuid.UUID]:
        settings = get_settings()
        access_token, expires_in = create_access_token(user.id)
        raw_refresh = generate_refresh_token()
        family_id = token_family_id or uuid.uuid4()
        expires_at = datetime.now(UTC) + timedelta(days=settings.refresh_token_expire_days)

        stored_refresh = await self._tokens.create(
            user_id=user.id,
            token_family_id=family_id,
            token_hash=hash_refresh_token(raw_refresh),
            expires_at=expires_at,
            user_agent=user_agent,
            ip_address=ip_address,
        )

        return (
            AuthTokenResponse(
                access_token=access_token,
                refresh_token=raw_refresh,
                token_type="bearer",
                expires_in=expires_in,
                user=UserResponse.model_validate(user),
            ),
            stored_refresh.id,
        )
