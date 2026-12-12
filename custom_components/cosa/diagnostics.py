"""Allowlisted diagnostics: no account, address, endpoint ID or raw response."""
from .const import DOMAIN


async def async_get_config_entry_diagnostics(hass, entry):
    return hass.data[DOMAIN][entry.entry_id]['coordinator'].adaptive.diagnostics()
