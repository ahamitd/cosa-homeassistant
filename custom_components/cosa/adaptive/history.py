"""Recorder bootstrap is optional and never guesses Cosa report row semantics."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from homeassistant.helpers import entity_registry as er

from .forecast import number


def align(streams, tolerance=45):
    """Align UTC state changes; never carry a state across long gaps."""
    anchors = streams.get('temperature', [])
    result = []
    for stamp, temp in anchors:
        row = {'timestamp': stamp, 'indoor': number(temp, 0, 50)}
        for key, values in streams.items():
            if key == 'temperature':
                continue
            matches = [(abs(other - stamp), value) for other, value in values if abs(other - stamp) <= tolerance]
            row[key] = min(matches, key=lambda item: item[0])[1] if matches else None
        if row['indoor'] is not None:
            result.append(row)
    return result


async def bootstrap(hass, entry):
    """Return diagnostic coverage only until raw regime/provenance is available.

    Existing legacy entities use defaults for absent heat/connectivity fields and
    optimistic targets. Their historical states cannot certify thermal training.
    """
    if 'recorder' not in hass.config.components:
        return {'reason': 'recorder_unavailable', 'rows': 0}
    registry = er.async_get(hass)
    wanted = {f'cosa_{entry.entry_id}_{suffix}' for suffix in ('temperature', 'heating', 'outdoor_temperature')}
    entities = [item.entity_id for item in er.async_entries_for_config_entry(registry, entry.entry_id)
                if item.unique_id in wanted]
    if not entities:
        return {'reason': 'recorder_entities_unavailable', 'rows': 0}
    try:
        from homeassistant.components.recorder import get_instance
        from homeassistant.components.recorder.history import get_significant_states
        end = datetime.now(timezone.utc)
        # One bounded day. Never import defaulted binary values as measured OFF.
        result = await get_instance(hass).async_add_executor_job(
            lambda: get_significant_states(hass, end - timedelta(days=1), end,
                                          entity_ids=entities, significant_changes_only=False,
                                          minimal_response=False, no_attributes=True))
        return {'reason': 'recorder_raw_provenance_unverified',
                'rows': sum(len(rows) for rows in result.values())}
    except Exception:
        return {'reason': 'recorder_unavailable', 'rows': 0}
