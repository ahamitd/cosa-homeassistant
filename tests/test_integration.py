"""Real HA entity classes, coordinator, Store and config entries; Cosa is mocked."""
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
import json
import inspect
import time

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
import logging

from custom_components.cosa.adaptive.engine import AdaptiveEngine
from custom_components.cosa.adaptive.command_gateway import CommandGateway
from custom_components.cosa.adaptive.storage import AdaptiveStorage
from custom_components.cosa.adaptive.types import Window
from custom_components.cosa import async_setup_entry, async_unload_entry
from custom_components.cosa.climate import CosaClimate
from custom_components.cosa.number import CosaCombiWorkRangeNumber, CosaCombiStopRangeNumber
from custom_components.cosa.config_flow import CosaOptionsFlow
from custom_components.cosa.sensor import adaptive_sensors


def config_entry(**kwargs):
    params = inspect.signature(ConfigEntry).parameters
    extras = {'discovery_keys': {}, 'options': {}, 'subentries_data': [], 'unique_id': None, 'state': ConfigEntryState.SETUP_IN_PROGRESS}
    return ConfigEntry(**{key: value for key, value in extras.items() if key in params}, **kwargs)


@pytest.fixture
async def context(tmp_path):
    hass = HomeAssistant(str(tmp_path))
    hass.config.time_zone = 'Europe/Istanbul'
    hass.config_entries = SimpleNamespace(async_forward_entry_setups=AsyncMock(), async_unload_platforms=AsyncMock(return_value=True))
    entry = config_entry(version=1, minor_version=1, domain='cosa', title='Synthetic',
                        data={'email': 'test@example.invalid', 'password': 'fake', 'endpoint_id': 'fixture'},
                        source='user', entry_id='entry-one')
    kwargs = {'config_entry': entry} if 'config_entry' in inspect.signature(DataUpdateCoordinator).parameters else {}
    coordinator = DataUpdateCoordinator(hass, logging.getLogger(__name__), name='fixture', **kwargs)
    coordinator.data = {'endpoint': {'temperature': 22, 'mode': 'schedule', 'option': 'home',
                                     'homeTemperature': 24, 'combiState': 'on', 'device': {'isConnected': True},
                                     'pidWindowLow': 0., 'pidWindowHigh': 0.}}
    yield hass, entry, coordinator
    await hass.async_stop()


async def test_off_does_not_load_or_save_or_attach_listener(context):
    hass, entry, coordinator = context
    engine = AdaptiveEngine(hass, entry, coordinator)
    engine.storage.load = AsyncMock()
    engine.storage.save = AsyncMock()
    with patch.object(coordinator, 'async_add_listener') as listen:
        await engine.start()
        engine.updated()
        await engine.stop()
    listen.assert_not_called()
    engine.storage.load.assert_not_called()
    engine.storage.save.assert_not_called()
    assert engine.windows == []
    assert engine.metrics['adaptive_status'] == 'disabled'


async def test_store_roundtrip_corrupt_and_isolation(context):
    hass, entry, coordinator = context
    store = AdaptiveStorage(hass, entry)
    now = time.time()
    windows = [Window(now-300, 22., 0., .5, 1., (0., 'fixture', 0., 0., True))]
    await store.save(store.payload(windows, [], []))
    assert (await store.load(now, 90))[0] == windows
    second = config_entry(version=1, minor_version=1, domain='cosa', title='Second', data={**entry.data, 'endpoint_id': 'other'}, source='user', entry_id='entry-two')
    assert (await AdaptiveStorage(hass, second).load(now, 90))[0] == []
    await store.store.async_save({'schema': 999})
    assert (await store.load(now, 90))[0] == [] and store.reason == 'storage_invalid'


async def test_gateway_never_sends_any_intent():
    gateway = CommandGateway()
    gateway.invalidate()
    for action in ('turbo', 'set_mode', 'hysteresis', 'restore', 'retry'):
        result = await gateway.execute({'action': action})
        assert not result['sent'] and result['generation'] == 1


async def test_legacy_ids_presets_and_zero_hysteresis(context):
    hass, entry, coordinator = context
    climate = CosaClimate(coordinator, entry)
    assert climate.unique_id == 'cosa_entry-one_climate'
    assert climate.preset_modes == ['Evde', 'Uyku', 'Dışarı', 'Manuel', 'Otomatik', 'Haftalık']
    assert climate.device_info['identifiers'] == {('cosa', 'entry-one')}
    coordinator.async_set_combi_range = AsyncMock(return_value=True)
    for cls, expected in ((CosaCombiWorkRangeNumber, (.3, 0.)), (CosaCombiStopRangeNumber, (0., .3))):
        entity = cls(coordinator, entry)
        entity.async_write_ha_state = MagicMock()
        await entity.async_set_native_value(.3)
        coordinator.async_set_combi_range.assert_awaited_with(*expected)


async def test_setup_unload_keeps_legacy_api_traffic(context):
    hass, entry, _ = context
    api = MagicMock()
    api.login = AsyncMock(return_value={'ok': True, 'token': 'fake'})
    api.get_endpoint_detail = AsyncMock(return_value={'temperature': 22, 'mode': 'manual', 'option': 'home'})
    api.get_reports = AsyncMock(return_value={})
    api.get_forecast = AsyncMock(return_value={})
    with patch('custom_components.cosa.CosaAPI', return_value=api), patch('custom_components.cosa.async_get_clientsession'), \
         patch.object(hass.config_entries, 'async_forward_entry_setups', new=AsyncMock()), \
         patch.object(hass.config_entries, 'async_unload_platforms', new=AsyncMock(return_value=True)):
        assert await async_setup_entry(hass, entry)
        coordinator = hass.data['cosa'][entry.entry_id]['coordinator']
        assert coordinator.adaptive.mode == 'off'
        assert api.get_endpoint_detail.await_count == 1 and api.get_reports.await_count == 1
        assert not api.set_mode.called and not api.set_target_temperatures.called
        assert await async_unload_entry(hass, entry)
        assert entry.entry_id not in hass.data['cosa']


async def test_learning_listener_cleanup_and_no_writes(context):
    hass, entry, coordinator = context
    object.__setattr__(entry, 'options', {'adaptive_mode': 'learning'})
    now = time.time()
    coordinator.data['forecast'] = {'hourly': [{'time': now+i*3600, 'temperature': 0.} for i in range(8)]}
    engine = AdaptiveEngine(hass, entry, coordinator)
    coordinator.adaptive = engine
    await engine.start()
    assert engine._remove_listener is not None
    assert all(entity.unique_id.startswith('cosa_entry-one_adaptive_') for entity in adaptive_sensors(coordinator, entry))
    await engine.stop()
    assert not coordinator._listeners
    assert engine._task.done()
    diagnostics = json.dumps(engine.diagnostics())
    for secret in ('test@example.invalid', 'password', 'endpoint_id', 'fake'):
        assert secret not in diagnostics


async def test_options_reject_invalid_plan(context):
    hass, entry, coordinator = context
    flow = CosaOptionsFlow(entry)
    flow.hass = hass
    result = await flow.async_step_init({'adaptive_mode': 'learning', 'adaptive_plan': '7 25:00 home'})
    assert result['errors'] == {'base': 'invalid_plan'}


async def test_recalculate_does_not_invent_measurement(context):
    hass, entry, coordinator = context
    object.__setattr__(entry, 'options', {'adaptive_mode': 'learning'})
    engine = AdaptiveEngine(hass, entry, coordinator)
    await engine.start()
    observed = engine.sample
    await engine.recalculate()
    assert engine.sample is observed
    await engine.stop()


async def test_unknown_active_option_is_forced_off(context):
    hass, entry, coordinator = context
    object.__setattr__(entry, 'options', {'adaptive_mode': 'active'})
    engine = AdaptiveEngine(hass, entry, coordinator)
    await engine.start()
    assert engine.mode == 'off' and not engine.windows
    await engine.stop()


async def test_manual_readback_and_race_cancel(context):
    hass, entry, coordinator = context
    object.__setattr__(entry, 'options', {'adaptive_mode': 'learning', 'adaptive_habits': True})
    engine = AdaptiveEngine(hass, entry, coordinator)
    await engine.start()
    engine.manual_requested()
    engine.manual_confirmable('sleep')
    coordinator.data['endpoint']['mode'] = 'manual'
    coordinator.data['endpoint']['option'] = 'sleep'
    engine.updated()
    assert engine.events[-1]['source'] == 'user_ha'
    engine.manual_confirmable('away')
    engine.manual_requested()  # A newer request invalidates the pending preference.
    coordinator.data['endpoint']['option'] = 'away'
    engine.updated()
    assert engine.events[-1]['source'] == 'external_unknown'
    await engine.stop()


async def test_forecast_repeat_keeps_original_receipt(context):
    hass, entry, coordinator = context
    object.__setattr__(entry, 'options', {'adaptive_mode': 'learning'})
    now = time.time()
    coordinator.data['forecast'] = {'hourly': [{'time': now+i*3600, 'temperature': 0.} for i in range(8)]}
    engine = AdaptiveEngine(hass, entry, coordinator)
    await engine.start()
    received = engine.forecast.received
    engine.updated()
    assert engine.forecast.received == received
    coordinator.last_update_success = False
    engine.updated()
    assert engine.metrics['adaptive_status'] == 'unavailable'
    await engine.stop()


async def test_engine_ready_forecasts_preheat_and_drift(context):
    from datetime import datetime
    from zoneinfo import ZoneInfo
    from custom_components.cosa.adaptive.types import Model
    hass, entry, coordinator = context
    now = time.time()
    local = datetime.fromtimestamp(now + 2*3600, ZoneInfo('Europe/Istanbul'))
    plan = f'{local.weekday()} {local.hour:02}:{local.minute:02} home'
    object.__setattr__(entry, 'options', {'adaptive_mode': 'learning', 'adaptive_preheat': True,
                                        'adaptive_plan': plan, 'adaptive_hysteresis': True,
                                        'adaptive_early_stop': True, 'adaptive_habits': True})
    coordinator.data['forecast'] = {'hourly': [{'time': now+i*3600, 'temperature': 6.} for i in range(8)]}
    coordinator.data['endpoint']['option'] = 'sleep'
    coordinator.data['endpoint']['sleepTemperature'] = 20
    coordinator.data['endpoint']['homeTemperature'] = 23
    engine = AdaptiveEngine(hass, entry, coordinator)
    await engine.start()
    if engine._task:
        await engine._task
    now = time.time()
    engine.model = Model(.02, 1., 0., outdoor_min=-3, outdoor_max=8, ready=True)
    engine.outcomes = {30: [(.1, .3)] * 20, 60: [(.2, .5)] * 20}
    engine._publish(now)
    assert engine.metrics['adaptive_status'] == 'ready'
    assert engine.metrics['adaptive_prediction_30m'] > 22
    assert engine.plan['control_allowed'] is False
    assert engine.metrics['adaptive_time_to_target'] == 0  # Current sleep target already met.
    assert engine.preview is not None
    engine.outcomes = {30: [(.5, .3)] * 20, 60: [(.8, .5)] * 20}
    engine._publish(now)
    assert engine.metrics['adaptive_status'] == 'degraded'
    engine._last_fit = now
    coordinator.data['endpoint']['calibration'] = 1
    engine.updated()
    assert engine.model is None and not engine.outcomes[30]
    await engine.stop()


async def test_reset_off_removes_only_local_model(context):
    hass, entry, coordinator = context
    engine = AdaptiveEngine(hass, entry, coordinator)
    now = time.time()
    rows = [Window(now-300, 22., 0., .5, 1., (0., 'fixture', .1, .2, True))]
    await engine.storage.save(engine.storage.payload(rows, [], []))
    await engine.reset()
    assert (await engine.storage.load(now, 90))[0] == []
    assert coordinator.data['endpoint']['homeTemperature'] == 24
    await engine.stop()


async def test_diagnostics_inspects_cached_reports_without_network_or_collection(context):
    from custom_components.cosa.diagnostics import async_get_config_entry_diagnostics
    hass, entry, coordinator = context
    coordinator.adaptive = AdaptiveEngine(hass, entry, coordinator)
    coordinator.api = MagicMock()
    coordinator.data['reports'] = {'data': [{'timestamp': 1797033600, 'temperature': 22,
                                            'combiState': 'on', 'token': 'private-token'}]}
    hass.data['cosa'] = {entry.entry_id: {'coordinator': coordinator}}
    result = await async_get_config_entry_diagnostics(hass, entry)
    assert result['mode'] == 'off'
    assert result['reports_evidence']['row_count'] == 1
    assert not result['reports_evidence']['training_imported']
    assert 'private-token' not in json.dumps(result)
    assert coordinator.data['reports']['data'][0]['token'] == 'private-token'
    assert not coordinator.api.mock_calls
    assert not coordinator.adaptive.windows


async def test_cached_report_bootstraps_provisional_model_and_preserves_reset(context):
    from test_report_history import report, NOW
    hass, entry, coordinator = context
    object.__setattr__(entry, 'options', {'adaptive_mode': 'learning'})
    now = time.time()
    raw = report(hours=48)
    offset = now-49*3600-NOW
    for row in raw['data']:
        row['time'] += offset
    coordinator.data['reports'] = raw
    coordinator.data['forecast'] = {'hourly': [{'time': now+i*3600, 'temperature': 0.} for i in range(8)]}
    coordinator.api = MagicMock()
    engine = AdaptiveEngine(hass, entry, coordinator)
    await engine.start()
    await engine._task
    assert engine.history['imported_windows'] > 200
    assert engine.model is not None and not engine.model.ready
    assert engine.model_source == 'cosa_report_provisional'
    assert engine.metrics['adaptive_history_samples'] > 200
    assert engine.metrics['adaptive_valid_samples'] == 0
    assert engine.metrics['adaptive_today_heat_request'] == 0
    assert not coordinator.api.mock_calls
    await engine.reset()
    if engine._task:
        await engine._task
    assert not engine.windows and engine.model is None
    cutoff = engine._report_reset_after
    await engine.stop()
    restarted = AdaptiveEngine(hass, entry, coordinator)
    await restarted.start()
    await restarted._task
    assert restarted._report_reset_after == cutoff
    assert not restarted.windows and restarted.model is None
    await restarted.stop()
