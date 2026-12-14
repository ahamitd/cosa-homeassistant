from dataclasses import replace
import json
import time

import pytest
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er

from custom_components.cosa.adaptive.beta import register
from custom_components.cosa.adaptive.comfort import Comfort
from custom_components.cosa.adaptive.engine import AdaptiveEngine
from custom_components.cosa.adaptive.optimizer import mpc_preview
from custom_components.cosa.adaptive.registry import enable_adaptive_sensors
from custom_components.cosa.adaptive.types import Model
from test_core import sample, forecast, NOW


def test_paired_time_and_comfort():
    c = Comfort(.2)
    for i in range(21):
        c.observe(replace(sample(NOW+15*i), target=22., indoor=[21.7, 21.8, 22.2, 22.3][i % 4], heat=i < 10))
    assert c.report(NOW+299)['in_band_percent'] is None
    report = c.report(NOW+300)
    assert report == dict(tolerance_c=.2, observed_minutes=5, request_minutes=2.5,
                          below_minutes=1.2, above_minutes=1.2, in_band_percent=50)
    assert c.report(NOW+300+86400)['request_minutes'] is None


def test_gaps_changes_and_partial_data_are_not_savings():
    c = Comfort(.2)
    for i in range(21):
        c.observe(replace(sample(NOW+15*i), target=22. if i % 2 else 23.))
    c.observe(sample(NOW+600))
    assert c.report(NOW+600)['observed_minutes'] == 0
    assert c.report(NOW+600)['request_minutes'] is None


async def test_stats_survive_reload_but_not_tolerance_change(context):
    hass, entry, coordinator = context
    object.__setattr__(entry, 'options', {'adaptive_mode': 'learning'})
    e = AdaptiveEngine(hass, entry, coordinator)
    end = int(time.time() // 300) * 300
    for i in range(21):
        e.comfort.observe(sample(end-300+15*i))
    await e.stop()
    reloaded = AdaptiveEngine(hass, entry, coordinator)
    await reloaded.start()
    assert reloaded.metrics['adaptive_request_24h'] == 5
    other = Comfort(.3)
    other.restore(reloaded.comfort.snapshot(), end)
    assert not other.bins
    await reloaded.reset()
    assert reloaded.metrics['adaptive_request_24h'] is None
    await reloaded.stop()


@pytest.mark.parametrize('strategy', ['eco', 'balanced', 'comfort'])
def test_no_trade_of_cold_minutes_for_shorter_runtime(strategy):
    model = Model(.02, 1., 0)
    candidate = mpc_preview(model, forecast(), NOW, 22, 23, strategy=strategy)
    assert candidate['lowest_after_recovery'] >= 22.8
    assert candidate['peak'] <= 23.2
    assert candidate['recovery_minutes'] > 0
    assert not candidate['control_allowed']
    assert mpc_preview(model, forecast(), NOW, 18, 23, strategy=strategy) is None


async def test_export_responds_only_for_one_learning_entry(context):
    hass, entry, coordinator = context
    object.__setattr__(entry, 'options', {'adaptive_mode': 'learning'})
    coordinator.adaptive = engine = AdaptiveEngine(hass, entry, coordinator)
    engine.metrics['password'] = 'private'
    engine.validation_summary[30] = {'mae': .12345, 'last_observed': 1234567890, 'bias': 'private'}
    hass.data['cosa'] = {'first': {'coordinator': coordinator}}
    register(hass)
    register(hass)

    async def call(data):
        return await hass.services.async_call('cosa', 'beta_summary', data, blocking=True, return_response=True)

    result = await call({})
    assert result['30min']['mae'] == .123
    assert result['version'] == json.loads(open('custom_components/cosa/manifest.json').read())['version']
    assert all(word not in json.dumps(result) for word in ('private', 'last_observed', 'password', 'first'))
    hass.data['cosa']['second'] = {'coordinator': coordinator}
    with pytest.raises(HomeAssistantError):
        await call({})
    assert await call({'config_entry_id': 'first'}) == result
    engine.mode = 'off'
    with pytest.raises(HomeAssistantError):
        await call({'config_entry_id': 'second'})


async def test_forecast_names_repair_only_blank_overrides(context):
    hass, entry, _ = context
    registry = er.async_get(hass)
    for minute, name in [(15, ''), (120, 'My forecast'), (30, '')]:
        row = registry.async_get_or_create('sensor', 'cosa',
                                           f'cosa_{entry.entry_id}_adaptive_prediction_{minute}m',
                                           config_entry=entry)
        registry.async_update_entity(row.entity_id, name=name)
        enable_adaptive_sensors(hass, entry)
        assert registry.async_get(row.entity_id).name == (None if minute == 15 else name)


def test_preheat_rejects_overshoot_and_cold_wait():
    from custom_components.cosa.adaptive.optimizer import preheat
    assert 'start' not in preheat(Model(.001, 12., 0), forecast(), NOW, 22, 21, NOW+300, 22.1)
    assert 'start' not in preheat(Model(.04, 2., 0), forecast(), NOW, 22, 22, NOW+7200, 23, 60)
