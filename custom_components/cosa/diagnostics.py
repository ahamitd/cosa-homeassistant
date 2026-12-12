"""Allowlisted diagnostics and bounded evidence from the already-fetched report."""
from .adaptive.report_evidence import report_evidence
from .const import DOMAIN


async def async_get_config_entry_diagnostics(hass, entry):
    coordinator = hass.data[DOMAIN][entry.entry_id]['coordinator']
    result = coordinator.adaptive.diagnostics()
    # Capture the current response reference; collector refresh replaces the payload.
    data = coordinator.data if isinstance(coordinator.data, dict) else {}
    result['reports_evidence'] = await hass.async_add_executor_job(
        report_evidence, data.get('reports'))
    return result
