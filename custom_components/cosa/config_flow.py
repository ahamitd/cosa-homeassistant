"""COSA Config Flow."""

from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import CosaAPI, CosaAPIError, CosaAuthError
from .const import DOMAIN, CONF_ENDPOINT_ID

_LOGGER = logging.getLogger(__name__)


class CosaConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """COSA config flow."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize flow."""
        self._email: str | None = None
        self._password: str | None = None
        self._endpoints: list[dict] = []

    async def _async_login(self, email: str, password: str) -> tuple[CosaAPI | None, str | None]:
        api = CosaAPI(async_get_clientsession(self.hass), email, password)
        try:
            await api.login()
        except CosaAuthError:
            return None, "invalid_auth"
        except CosaAPIError as err:
            _LOGGER.warning("COSA bağlantı hatası: %s", err)
            return None, "cannot_connect"
        except Exception:  # noqa: BLE001
            _LOGGER.exception("COSA login sırasında beklenmeyen hata")
            return None, "unknown"
        return api, None

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """İlk adım - kullanıcı bilgileri."""
        errors: dict[str, str] = {}

        if user_input is not None:
            email = user_input[CONF_EMAIL]
            password = user_input[CONF_PASSWORD]

            api, error = await self._async_login(email, password)
            if error:
                errors["base"] = error
            else:
                self._email = email
                self._password = password
                try:
                    endpoints = await api.get_endpoints()
                except CosaAPIError as err:
                    _LOGGER.warning("COSA cihaz listesi alınamadı: %s", err)
                    endpoints = None
                    errors["base"] = "cannot_connect"

                if endpoints:
                    self._endpoints = endpoints
                    if len(endpoints) == 1:
                        endpoint = endpoints[0]
                        await self.async_set_unique_id(str(endpoint.get("id")))
                        self._abort_if_unique_id_configured()
                        return self.async_create_entry(
                            title=endpoint.get("name", "COSA"),
                            data={
                                CONF_EMAIL: email,
                                CONF_PASSWORD: password,
                                CONF_ENDPOINT_ID: endpoint.get("id"),
                            },
                        )
                    return await self.async_step_select_endpoint()
                if endpoints is not None:
                    errors["base"] = "no_devices"

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_EMAIL): str,
                    vol.Required(CONF_PASSWORD): str,
                }
            ),
            errors=errors,
        )

    async def async_step_select_endpoint(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Cihaz seçimi adımı."""
        if user_input is not None:
            endpoint_id = user_input[CONF_ENDPOINT_ID]
            await self.async_set_unique_id(str(endpoint_id))
            self._abort_if_unique_id_configured()

            endpoint_name = "COSA"
            for ep in self._endpoints:
                if ep.get("id") == endpoint_id:
                    endpoint_name = ep.get("name", "COSA")
                    break

            return self.async_create_entry(
                title=endpoint_name,
                data={
                    CONF_EMAIL: self._email,
                    CONF_PASSWORD: self._password,
                    CONF_ENDPOINT_ID: endpoint_id,
                },
            )

        endpoint_options = {
            ep.get("id"): ep.get("name", f"Cihaz {i+1}")
            for i, ep in enumerate(self._endpoints)
        }

        return self.async_show_form(
            step_id="select_endpoint",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_ENDPOINT_ID): vol.In(endpoint_options),
                }
            ),
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> FlowResult:
        """Şifre değiştiğinde veya oturum geçersiz olduğunda yeniden giriş iste."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Yeni şifreyi al ve doğrula."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}

        if user_input is not None:
            email = user_input.get(CONF_EMAIL, entry.data[CONF_EMAIL])
            password = user_input[CONF_PASSWORD]
            _, error = await self._async_login(email, password)
            if error:
                errors["base"] = error
            else:
                return self.async_update_reload_and_abort(
                    entry,
                    data_updates={CONF_EMAIL: email, CONF_PASSWORD: password},
                )

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_EMAIL, default=entry.data.get(CONF_EMAIL, "")): str,
                    vol.Required(CONF_PASSWORD): str,
                }
            ),
            errors=errors,
        )
