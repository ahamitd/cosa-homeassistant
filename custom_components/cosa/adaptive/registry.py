"""Upgrade integration-disabled adaptive sensors without overriding user choices."""
from homeassistant.helpers import entity_registry as er


def enable_adaptive_sensors(hass, entry):
    registry = er.async_get(hass)
    prefix = f'cosa_{entry.entry_id}_adaptive_'
    for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
        if (entity.platform == 'cosa' and entity.domain == 'sensor'
                and entity.unique_id.startswith(prefix)
                and entity.disabled_by == er.RegistryEntryDisabler.INTEGRATION):
            registry.async_update_entity(entity.entity_id, disabled_by=None)
