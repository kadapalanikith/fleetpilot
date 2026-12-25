import asyncio
import logging
from datetime import datetime
from typing import Any

import httpx

from app.core.config import get_settings
from app.integrations.traccar.exceptions import (
    TraccarAPIError,
    TraccarAuthError,
    TraccarConnectionError,
)
from app.integrations.traccar.schemas import (
    TraccarDevice,
    TraccarPosition,
    TraccarServerInfo,
)

logger = logging.getLogger("fleetpilot.traccar.client")


class TraccarClient:
    """Async REST client for an independent Traccar GPS server."""

    def __init__(
        self,
        *,
        base_url: str | None = None,
        email: str | None = None,
        password: str | None = None,
        timeout_seconds: float | None = None,
        max_retries: int | None = None,
    ) -> None:
        settings = get_settings()
        self._base_url = (base_url or settings.traccar_base_url).rstrip("/")
        self._email = email or settings.traccar_api_email
        self._password = password or settings.traccar_api_password
        self._timeout = timeout_seconds or settings.traccar_timeout_seconds
        self._max_retries = (
            max_retries if max_retries is not None else settings.traccar_max_retries
        )
        self._session_cookie: str | None = None
        self._auth_lock = asyncio.Lock()

    @property
    def base_url(self) -> str:
        return self._base_url

    def _build_client(self) -> httpx.AsyncClient:
        cookies = {"JSESSIONID": self._session_cookie} if self._session_cookie else None
        return httpx.AsyncClient(
            base_url=self._base_url,
            timeout=httpx.Timeout(self._timeout),
            cookies=cookies,
            headers={"Accept": "application/json"},
        )

    async def check_health(self) -> TraccarServerInfo | None:
        try:
            async with httpx.AsyncClient(
                base_url=self._base_url,
                timeout=httpx.Timeout(3.0),
            ) as client:
                res = await client.get("/api/server")
                if res.status_code == 200:
                    return TraccarServerInfo.model_validate(res.json())
        except Exception:
            return None
        return None

    async def authenticate(self, *, force: bool = False) -> str:
        async with self._auth_lock:
            if self._session_cookie and not force:
                return self._session_cookie

            try:
                async with httpx.AsyncClient(
                    base_url=self._base_url,
                    timeout=httpx.Timeout(self._timeout),
                ) as client:
                    res = await client.post(
                        "/api/session",
                        data={"email": self._email, "password": self._password},
                    )

                    # On a fresh Traccar 6.x database with zero users, the first POST /api/users
                    # creates the initial administrator account.
                    if res.status_code == 401:
                        bootstrap = await client.post(
                            "/api/users",
                            json={
                                "name": "FleetPilot Service",
                                "email": self._email,
                                "password": self._password,
                            },
                        )
                        if bootstrap.status_code in (200, 201):
                            logger.info("Bootstrapped initial Traccar service admin account")
                            res = await client.post(
                                "/api/session",
                                data={"email": self._email, "password": self._password},
                            )

                    if res.status_code != 200:
                        raise TraccarAuthError(
                            f"Traccar authentication failed with status {res.status_code}"
                        )

                    jsessionid = res.cookies.get("JSESSIONID") or client.cookies.get("JSESSIONID")
                    if not jsessionid:
                        raise TraccarAuthError("Traccar login succeeded but JSESSIONID was missing")

                    self._session_cookie = jsessionid
                    return jsessionid
            except TraccarAuthError:
                raise
            except httpx.HTTPError as exc:
                raise TraccarConnectionError(f"Failed to connect to Traccar: {exc}") from exc

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> httpx.Response:
        await self.authenticate()

        last_exc: Exception | None = None
        for attempt in range(self._max_retries + 1):
            try:
                async with self._build_client() as client:
                    res = await client.request(method, path, params=params, json=json_body)

                if res.status_code == 401 and attempt == 0:
                    await self.authenticate(force=True)
                    continue

                if res.status_code >= 500 and attempt < self._max_retries:
                    await asyncio.sleep(0.3 * (attempt + 1))
                    continue

                if res.status_code >= 400:
                    raise TraccarAPIError(res.status_code, res.text[:300])

                return res
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_exc = exc
                if attempt < self._max_retries:
                    await asyncio.sleep(0.3 * (attempt + 1))
                    continue
                raise TraccarConnectionError(f"Traccar request error: {exc}") from exc

        raise TraccarConnectionError(f"Traccar request failed after retries: {last_exc}")

    async def list_devices(self, *, unique_id: str | None = None) -> list[TraccarDevice]:
        params = {"uniqueId": unique_id} if unique_id else None
        res = await self._request("GET", "/api/devices", params=params)
        return [TraccarDevice.model_validate(item) for item in res.json()]

    async def get_device(self, traccar_device_id: int) -> TraccarDevice | None:
        devices = await self.list_devices()
        for dev in devices:
            if dev.id == traccar_device_id:
                return dev
        return None

    async def create_device(
        self,
        *,
        name: str,
        unique_id: str,
        disabled: bool = False,
    ) -> TraccarDevice:
        res = await self._request(
            "POST",
            "/api/devices",
            json_body={"name": name, "uniqueId": unique_id, "disabled": disabled},
        )
        return TraccarDevice.model_validate(res.json())

    async def update_device(
        self,
        *,
        traccar_device_id: int,
        name: str,
        unique_id: str,
        disabled: bool = False,
    ) -> TraccarDevice:
        res = await self._request(
            "PUT",
            f"/api/devices/{traccar_device_id}",
            json_body={
                "id": traccar_device_id,
                "name": name,
                "uniqueId": unique_id,
                "disabled": disabled,
            },
        )
        return TraccarDevice.model_validate(res.json())

    async def delete_device(self, traccar_device_id: int) -> None:
        await self._request("DELETE", f"/api/devices/{traccar_device_id}")

    async def get_positions(
        self,
        *,
        device_id: int | None = None,
        from_dt: datetime | None = None,
        to_dt: datetime | None = None,
    ) -> list[TraccarPosition]:
        params: dict[str, Any] = {}
        if device_id is not None:
            params["deviceId"] = device_id
        if from_dt is not None:
            params["from"] = from_dt.isoformat()
        if to_dt is not None:
            params["to"] = to_dt.isoformat()
        res = await self._request("GET", "/api/positions", params=params or None)
        return [TraccarPosition.model_validate(item) for item in res.json()]
