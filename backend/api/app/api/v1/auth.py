from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_optional_current_user
from app.core.config import get_settings
from app.core.database import get_db
from app.core.rate_limit import enforce_auth_rate_limit, get_client_ip
from app.core.security import clear_auth_cookies, set_auth_cookies
from app.models.user import User
from app.schemas.auth import (
    AuthTokenResponse,
    CurrentUserResponse,
    LoginRequest,
    LogoutRequest,
    MessageResponse,
    RefreshRequest,
    RegisterRequest,
)
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["authentication"])


@router.post(
    "/register",
    response_model=AuthTokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new FleetPilot user account",
)
async def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> AuthTokenResponse:
    await enforce_auth_rate_limit(request, "register")
    service = AuthService(db)
    result = await service.register(
        payload,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("User-Agent"),
    )
    set_auth_cookies(response, result.access_token, result.refresh_token, result.expires_in)
    return result


@router.post(
    "/login",
    response_model=AuthTokenResponse,
    summary="Authenticate with email and password",
)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> AuthTokenResponse:
    await enforce_auth_rate_limit(request, "login")
    service = AuthService(db)
    result = await service.login(
        payload,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("User-Agent"),
    )
    set_auth_cookies(response, result.access_token, result.refresh_token, result.expires_in)
    return result


@router.post(
    "/refresh",
    response_model=AuthTokenResponse,
    summary="Rotate refresh token and issue a new access token",
)
async def refresh(
    request: Request,
    response: Response,
    payload: RefreshRequest | None = None,
    db: AsyncSession = Depends(get_db),
) -> AuthTokenResponse:
    await enforce_auth_rate_limit(request, "refresh")
    settings = get_settings()
    raw_refresh = (
        (payload.refresh_token if payload else None)
        or request.cookies.get(settings.refresh_cookie_name)
    )
    service = AuthService(db)
    result = await service.refresh(
        raw_refresh,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("User-Agent"),
    )
    set_auth_cookies(response, result.access_token, result.refresh_token, result.expires_in)
    return result


@router.post(
    "/logout",
    response_model=MessageResponse,
    summary="Revoke current refresh token family and clear auth cookies",
)
async def logout(
    request: Request,
    response: Response,
    payload: LogoutRequest | None = None,
    current_user: User | None = Depends(get_optional_current_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    settings = get_settings()
    raw_refresh = (
        (payload.refresh_token if payload else None)
        or request.cookies.get(settings.refresh_cookie_name)
    )
    service = AuthService(db)
    await service.logout(
        raw_refresh,
        actor_user_id=current_user.id if current_user else None,
        ip_address=get_client_ip(request),
    )
    clear_auth_cookies(response)
    return MessageResponse(message="Logged out successfully")


@router.get(
    "/me",
    response_model=CurrentUserResponse,
    summary="Get the authenticated user and their organization memberships",
)
async def me(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CurrentUserResponse:
    service = AuthService(db)
    return await service.get_current_user_profile(current_user)
