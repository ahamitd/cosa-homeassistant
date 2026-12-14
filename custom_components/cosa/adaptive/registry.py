"""Upgrade integration-disabled adaptive sensors without overriding user choices."""
from homeassistant.helpers import entity_registry as er


def enable_adaptive_sensors(hass, entry):
    registry = er.async_get(hass)
    prefix = f'cosa_{entry.entry_id}_adaptive_'
    for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
        # An empty name hides the translated forecast horizon behind the device name.
        if (entity.platform == 'cosa' and entity.domain == 'sensor' and entity.name == ''
                and entity.unique_id in (prefix + 'prediction_15m', prefix + 'prediction_120m')):
            registry.async_update_entity(entity.entity_id, name=None)
        if (entity.platform == 'cosa' and entity.domain == 'sensor'
                and entity.unique_id.startswith(prefix)
                and entity.disabled_by == er.RegistryEntryDisabler.INTEGRATION):
            registry.async_update_entity(entity.entity_id, disabled_by=None)
