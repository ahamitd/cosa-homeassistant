"""Opt-in local HA response. No raw rows, identifiers, schedules or timestamps."""
from math import isfinite
import time

import voluptuous as vol
from homeassistant.core import SupportsResponse
from homeassistant.exceptions import HomeAssistantError

from ..const import DOMAIN


def summary(engine):
    def numeric(values, keys):
        return {key: round(v, 3) if type(v := values.get(key)) in (float, int)
                and isfinite(v) and abs(v) < 1_000_000 else None for key in keys}

    model = engine.model
    result = {'schema': 1, 'version': '1.1.0b8',
              'model': model.kind if model and model.kind in ('rc', 'rate_baseline') else None,
              'comfort_24h': engine.comfort.report(time.time()),
              'model_days': model.days if model else None, 'cycles': model.cycles if model else None}
    result.update(numeric(engine.metrics, ('adaptive_valid_samples', 'adaptive_history_samples')))
    for horizon in (30, 60):
        result[f'{horizon}min'] = numeric(engine.validation_summary.get(horizon, {}), (
            'samples', 'candidate_samples', 'fallback_samples', 'scenario_matched_samples',
            'scenario_changed_samples', 'mae', 'bias', 'p90_absolute_error', 'persistence_mae',
            'candidate_mae', 'candidate_persistence_mae', 'conditional_mae', 'conditional_persistence_mae'))
    return result


def register(hass):
    if hass.services.has_service(DOMAIN, 'beta_summary'):
        return

    async def handle(call):
        entries = {key: row['coordinator'] for key, row in hass.data[DOMAIN].items()
                   if isinstance(row, dict) and 'coordinator' in row}
        key = call.data.get('config_entry_id')
        if key is None and len(entries) == 1:
            key = next(iter(entries))
        if key not in entries:
            raise HomeAssistantError('Select one loaded Cosa integration')
        engine = entries[key].adaptive
        if engine.mode != 'learning' or engine._closed:
            raise HomeAssistantError('Cosa learning is not running')
        return summary(engine)

    hass.services.async_register(DOMAIN, 'beta_summary', handle,
                                 schema=vol.Schema({vol.Optional('config_entry_id'): str}),
                                 supports_response=SupportsResponse.ONLY)
