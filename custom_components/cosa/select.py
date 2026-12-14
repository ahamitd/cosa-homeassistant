"""Adaptive observation opt-in. Active control is intentionally unavailable."""
from homeassistant.components.select import SelectEntity
from homeassistant.const import EntityCategory
from homeassistant.exceptions import HomeAssistantError

from .adaptive.entity import AdaptiveEntity
from .const import DOMAIN


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]['coordinator']
    async_add_entities([AdaptiveMode(coordinator, entry, 'adaptive_mode')])


class AdaptiveMode(AdaptiveEntity, SelectEntity):
    _attr_entity_category = EntityCategory.CONFIG
    _attr_options = ['off', 'learning']

    @property
    def current_option(self):
        return self.engine.mode

    async def async_select_option(self, option):
        if option not in self._attr_options:
            raise HomeAssistantError('Active control has no verified Cosa rollback capability')
        self.hass.config_entries.async_update_entry(self._entry, options={**self._entry.options, 'adaptive_mode': option})
