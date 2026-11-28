"""COSA Smart Thermostat API Client."""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Optional

import aiohttp

from .const import (
    API_BASE_URL,
    API_TIMEOUT,
    ENDPOINT_LOGIN,
    ENDPOINT_GET_ENDPOINTS,
    ENDPOINT_GET_ENDPOINT,
    ENDPOINT_SET_MODE,
    ENDPOINT_SET_TARGET_TEMPERATURES,
    ENDPOINT_GET_FORECAST,
    ENDPOINT_SET_DEVICE_SETTINGS,
    ENDPOINT_SET_COMBI_SETTINGS,
    ENDPOINT_GET_REPORTS,
    HEADER_USER_AGENT,
    HEADER_CONTENT_TYPE,
    HEADER_PROVIDER,
    ERROR_INVALID_CREDENTIALS,
    TOKEN_ERROR_CODES,
)

_LOGGER = logging.getLogger(__name__)


class CosaAPIError(Exception):
    """COSA API hatası."""
    pass


class CosaAuthError(CosaAPIError):
    """Kimlik doğrulama hatası."""
    pass


def _error_code(data: dict[str, Any]) -> Optional[int]:
    if data.get("ok") != 0:
        return None
    try:
        return int(data.get("code"))
    except (TypeError, ValueError):
        return None


def _is_token_error(status: int, data: dict[str, Any]) -> bool:
    return status in (401, 403) or _error_code(data) in TOKEN_ERROR_CODES


class CosaAPI:
    """COSA Termostat API İstemcisi."""

    def __init__(
        self,
        session: Optional[aiohttp.ClientSession] = None,
        email: Optional[str] = None,
        password: Optional[str] = None,
    ) -> None:
        self._session = session
        self._own_session = False
        self._email = email
        self._password = password
        self._token: Optional[str] = None
        self._login_lock = asyncio.Lock()

    @property
    def token(self) -> Optional[str]:
        return self._token

    async def _get_session(self) -> aiohttp.ClientSession:
        """Session al veya oluştur."""
        if self._session is None:
            self._session = aiohttp.ClientSession()
            self._own_session = True
        return self._session

    async def close(self) -> None:
        """Kendi oluşturduğumuz session'ı kapat."""
        if self._own_session and self._session:
            await self._session.close()
            self._session = None

    def _get_base_headers(self) -> dict[str, str]:
        return {
            "User-Agent": HEADER_USER_AGENT,
            "Content-Type": HEADER_CONTENT_TYPE,
            "provider": HEADER_PROVIDER,
            "Accept": "*/*",
        }

    def _get_auth_headers(self) -> dict[str, str]:
        headers = self._get_base_headers()
        if self._token:
            headers["authtoken"] = self._token
        return headers

    async def _raw_post(
        self, path: str, payload: dict[str, Any], headers: dict[str, str]
    ) -> tuple[int, dict[str, Any]]:
        session = await self._get_session()
        try:
            async with session.post(
                f"{API_BASE_URL}{path}",
                json=payload,
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=API_TIMEOUT),
            ) as response:
                if response.status in (401, 403):
                    return response.status, {"ok": 0, "code": response.status}
                data = await response.json(content_type=None)
        except asyncio.TimeoutError as err:
            raise CosaAPIError(f"Zaman aşımı: {path}") from err
        except (aiohttp.ClientError, ValueError) as err:
            raise CosaAPIError(f"Bağlantı hatası: {err}") from err
        if not isinstance(data, dict):
            raise CosaAPIError(f"Beklenmeyen yanıt: {path}")
        return response.status, data

    async def login(self) -> str:
        """Kayıtlı bilgilerle login ol ve token'ı sakla."""
        if not self._email or not self._password:
            raise CosaAuthError("E-posta veya şifre yok")
        _, data = await self._raw_post(
            ENDPOINT_LOGIN,
            {"email": self._email, "password": self._password},
            self._get_base_headers(),
        )
        token = data.get("authToken")
        if _error_code(data) == ERROR_INVALID_CREDENTIALS:
            self._token = None
            raise CosaAuthError("E-posta veya şifre hatalı")
        if data.get("ok") == 0 or not token:
            self._token = None
            raise CosaAPIError(f"Login başarısız: {data.get('code', 'unknown')}")
        self._token = token
        return token

    async def _relogin(self, stale_token: Optional[str]) -> None:
        async with self._login_lock:
            # Another request may have refreshed the token while we waited.
            if self._token and self._token != stale_token:
                return
            await self.login()

    async def _post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        """Yetkili istek at; token geçersizse bir kez yeniden login olup tekrar dene."""
        if self._token is None:
            await self._relogin(None)
        used_token = self._token
        status, data = await self._raw_post(path, payload, self._get_auth_headers())
        if _is_token_error(status, data):
            _LOGGER.debug("%s token reddedildi (%s), yeniden login deneniyor", path, data.get("code"))
            await self._relogin(used_token)
            status, data = await self._raw_post(path, payload, self._get_auth_headers())
            if _is_token_error(status, data):
                raise CosaAuthError(f"Yetki reddedildi: {path}")
        return data

    async def get_endpoints(self) -> list[dict[str, Any]]:
        """Endpoint listesini al."""
        data = await self._post(ENDPOINT_GET_ENDPOINTS, {})
        if data.get("ok") == 0:
            return []
        return data.get("endpoints", [])

    async def get_endpoint_detail(self, endpoint_id: str) -> dict[str, Any]:
        """Endpoint detaylarını al."""
        data = await self._post(ENDPOINT_GET_ENDPOINT, {"endpoint": endpoint_id})
        if data.get("ok") == 0:
            raise CosaAPIError(f"API hatası: {data.get('code')}")
        return data.get("endpoint", {})

    async def get_forecast(self, place_id: str) -> dict[str, Any]:
        """Hava durumu tahminini al."""
        try:
            data = await self._post(ENDPOINT_GET_FORECAST, {"place": place_id})
        except CosaAPIError as err:
            _LOGGER.debug("Forecast alınamadı: %s", err)
            return {}
        if data.get("ok") == 0:
            return {}
        return data

    async def set_mode(
        self, endpoint_id: str, mode: str, option: Optional[str] = None,
        duration: Optional[int] = None, rollback: Optional[dict[str, Any]] = None,
    ) -> bool:
        """Mod değiştir (Turbo ve Havalandırma süreleri dahil)."""
        payload: dict[str, Any] = {"endpoint": endpoint_id, "mode": mode}
        if option:
            payload["option"] = option
        if duration is not None:
            payload["duration"] = int(duration)
        if rollback:
            payload["rollback"] = rollback

        _LOGGER.debug("set_mode payload: %s", payload)
        data = await self._post(ENDPOINT_SET_MODE, payload)
        _LOGGER.debug("set_mode response: %s", data)
        return data.get("ok") == 1

    async def _post_command(self, path: str, payload: dict[str, Any]) -> bool:
        _LOGGER.debug("%s payload: %s", path, payload)
        try:
            data = await self._post(path, payload)
        except CosaAPIError as err:
            _LOGGER.error("%s hatası: %s", path, err)
            return False
        _LOGGER.debug("%s response: %s", path, data)
        return data.get("ok") == 1

    async def set_target_temperatures(
        self, endpoint_id: str,
        home: float, away: float, sleep: float, custom: float,
    ) -> bool:
        """Hedef sıcaklıkları ayarla."""
        payload = {
            "endpoint": endpoint_id,
            "targetTemperatures": {
                "home": home, "away": away, "sleep": sleep, "custom": custom
            }
        }
        return await self._post_command(ENDPOINT_SET_TARGET_TEMPERATURES, payload)

    async def set_combi_settings(
        self, endpoint_id: str,
        combi_settings: Optional[dict] = None,
        child_lock: Optional[bool] = None,
    ) -> bool:
        """Kombi ayarlarını (çalışma ve durma aralığı PID ayarları) ayarla."""
        settings = {}
        if combi_settings:
            for key, value in combi_settings.items():
                if key not in ["cooling", "childLock"]:
                    settings[key] = value

        if "heating" not in settings:
            settings["heating"] = True

        payload: dict[str, Any] = {
            "endpoint": endpoint_id,
            "combiSettings": settings
        }
        if child_lock is not None:
            payload["childLock"] = child_lock
        return await self._post_command(ENDPOINT_SET_COMBI_SETTINGS, payload)

    async def set_device_settings(
        self, endpoint_id: str,
        calibration: Optional[float] = None,
        open_window_enable: Optional[bool] = None,
        open_window_duration: Optional[int] = None,
    ) -> bool:
        """Cihaz ayarlarını (kalibrasyon, açık pencere) ayarla."""
        payload: dict[str, Any] = {"endpoint": endpoint_id}
        if calibration is not None:
            payload["calibration"] = round(float(calibration), 1)
        if open_window_enable is not None:
            payload["openWindowEnable"] = bool(open_window_enable)
        if open_window_duration is not None:
            payload["openWindowDuration"] = int(open_window_duration)
        return await self._post_command(ENDPOINT_SET_DEVICE_SETTINGS, payload)

    async def get_reports(self, endpoint_id: str) -> dict[str, Any]:
        """Rapor verilerini al (son 24 saat)."""
        try:
            data = await self._post(ENDPOINT_GET_REPORTS, {"endpoint": endpoint_id})
        except CosaAPIError as err:
            _LOGGER.warning("Rapor verisi alınamadı: %s", err)
            return {}
        if data.get("ok") == 0:
            _LOGGER.warning("Rapor verisi alınamadı")
            return {}
        # {"report": {"data": [...], "stats": {...}, "summary": {...}}, "ok": 1}
        return data.get("report", {})
