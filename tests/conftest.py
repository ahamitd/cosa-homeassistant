"""No network tests: all Cosa traffic uses a scripted fake session."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from types import SimpleNamespace
from unittest.mock import AsyncMock
import inspect
import logging

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator


def config_entry(**kwargs):
    params = inspect.signature(ConfigEntry).parameters
    extras = {'discovery_keys': {}, 'options': {}, 'subentries_data': [], 'unique_id': None, 'state': ConfigEntryState.SETUP_IN_PROGRESS}
    return ConfigEntry(**{key: value for key, value in extras.items() if key in params}, **kwargs)


@pytest.fixture
async def context(tmp_path):
    hass = HomeAssistant(str(tmp_path))
    hass.config.time_zone = 'Europe/Istanbul'
    await er.async_load(hass)
    hass.config_entries = SimpleNamespace(async_forward_entry_setups=AsyncMock(), async_unload_platforms=AsyncMock(return_value=True))
    entry = config_entry(version=1, minor_version=1, domain='cosa', title='Synthetic',
                        data={'email': 'test@example.invalid', 'password': 'fake', 'endpoint_id': 'fixture'},
                        source='user', entry_id='entry-one')
    hass.config_entries.async_get_entry = lambda entry_id: entry if entry_id == entry.entry_id else None
    kwargs = {'config_entry': entry} if 'config_entry' in inspect.signature(DataUpdateCoordinator).parameters else {}
    coordinator = DataUpdateCoordinator(hass, logging.getLogger(__name__), name='fixture', **kwargs)
    coordinator.data = {'endpoint': {'temperature': 22, 'mode': 'schedule', 'option': 'home',
                                     'homeTemperature': 24, 'combiState': 'on', 'device': {'isConnected': True},
                                     'pidWindowLow': 0., 'pidWindowHigh': 0.}}
    yield hass, entry, coordinator
    await hass.async_stop()
