"""Entry-local analysis and explicitly armed reset."""
from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.exceptions import HomeAssistantError

from .adaptive.entity import AdaptiveEntity
from .const import DOMAIN


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator = hass.data[DOMAIN][entry.entry_id]['coordinator']
    async_add_entities([AdaptiveButton(coordinator, entry, key) for key in
                        ('adaptive_recalculate', 'adaptive_reset_model')])


class AdaptiveButton(AdaptiveEntity, ButtonEntity):
    _attr_entity_category = EntityCategory.CONFIG

    async def async_press(self):
        if self._key == 'adaptive_reset_model':
            if not self._entry.options.get('adaptive_allow_reset', False):
                raise HomeAssistantError('Enable model reset in COSA options before deleting local adaptive data')
            await self.engine.reset()
            self.hass.config_entries.async_update_entry(self._entry, options={**self._entry.options, 'adaptive_allow_reset': False})
        else:
            await self.engine.recalculate()
