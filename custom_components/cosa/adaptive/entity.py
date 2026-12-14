"""Shared device association without changing legacy IDs."""
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity


class AdaptiveEntity(CoordinatorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, entry, key):
        super().__init__(coordinator)
        self.engine = coordinator.adaptive
        self._key = key
        self._entry = entry
        self._attr_unique_id = f'cosa_{entry.entry_id}_{key}'
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(identifiers={('cosa', entry.entry_id)})
