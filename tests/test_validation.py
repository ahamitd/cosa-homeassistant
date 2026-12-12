"""Future observations remain evidence after restart, never inferred across gaps."""
import copy
import time
from unittest.mock import patch

import pytest
from homeassistant.helpers import entity_registry as er

from custom_components.cosa.adaptive.engine import AdaptiveEngine
from custom_components.cosa.adaptive.registry import enable_adaptive_sensors
from custom_components.cosa.adaptive.storage import AdaptiveStorage
from custom_components.cosa.adaptive.types import Model, Window
from custom_components.cosa.adaptive.validation import decode_records, summarize, MAX_RECORDS
from custom_components.cosa.sensor import adaptive_sensors


def record(now, horizon=30, error=.1, baseline=.3, matched=True, regime=None):
    return {'issued': now - horizon * 60, 'observed': now, 'horizon': horizon,
            'error': error, 'baseline_error': baseline, 'scenario_matched': matched,
            'family': list(regime or (0., 'fixture', 0., 0., None, 0)) + ['live', 'rc'],
            'coefficients': [.02, 1., 0., .5], 'basis': 'conditional_model'}


def test_validation_signed_bias_p90_and_changed_scenario_not_hidden():
    now = time.time()
    rows = [record(now, error=-.1), record(now, error=.3, matched=False)]
    summary, eligible = summarize(rows, rows[0]['family'], now)
    assert summary[30]['samples'] == 2
    assert summary[30]['mae'] == pytest.approx(.2)
    assert summary[30]['bias'] == pytest.approx(.1)
    assert summary[30]['p90_absolute_error'] == .3
    assert summary[30]['scenario_changed_samples'] == 1
    assert eligible[30] == [(.1, .3)]
    assert summary[60]['mae'] is None


def test_validation_filters_stale_other_model_family_and_persistence_readiness():
    now = time.time()
    row = record(now)
    stale = record(now-8*86400)
    other = record(now)
    other['family'][-1] = 'rate_baseline'
    fallback = record(now)
    fallback['basis'] = 'persistence_model_not_better'
    summary, eligible = summarize([row, stale, other, fallback], row['family'], now)
    assert summary[30]['samples'] == 2
    assert len(eligible[30]) == 1
    assert decode_records([stale], now) == []


@pytest.mark.parametrize('field,value', [('error', float('nan')), ('basis', 'invented'),
                                      ('observed', 0), ('family', []), ('horizon', True),
                                      ('coefficients', [-.1, 1, 0, 0]), ('token', 'fake')])
def test_validation_rejects_corruption_and_unknown_fields(field, value):
    now = time.time()
    row = record(now)
    row[field] = value
    with pytest.raises(ValueError):
        decode_records([row], now)
    with pytest.raises(ValueError):
        decode_records([record(now)] * (MAX_RECORDS+1), now)


async def test_validation_store_roundtrip_old_store_and_isolated_corruption(context):
    hass, entry, _ = context
    now = time.time()
    row = record(now)
    windows = [Window(now-300, 22., 0., .5, 1., (0., 'fixture', 0., 0., None, 0))]
    store = AdaptiveStorage(hass, entry)
    await store.save(store.payload(windows, [], [], [row]))
    reloaded = AdaptiveStorage(hass, entry)
    assert (await reloaded.load(now, 90))[0] == windows
    assert reloaded.validation_records == [row]
    corrupt = store.payload(windows, [], [], [{'password': 'fake'}])
    await store.save(corrupt)
    assert (await reloaded.load(now, 90))[0] == windows
    assert reloaded.validation_reason == 'validation_invalid'
    assert reloaded.validation_records == []
    legacy = store.payload(windows, [], [])
    legacy.pop('validation')
    await store.save(legacy)
    assert (await AdaptiveStorage(hass, entry).load(now, 90))[0] == windows


async def test_sensor_defaults_and_existing_registry_upgrade_preserves_user_choices(context):
    hass, entry, coordinator = context
    coordinator.adaptive = AdaptiveEngine(hass, entry, coordinator)
    assert all(sensor.entity_registry_enabled_default for sensor in adaptive_sensors(coordinator, entry))
    registry = er.async_get(hass)
    fixtures = [
        ('adaptive_prediction_30m', er.RegistryEntryDisabler.INTEGRATION, True),
        ('adaptive_prediction_60m', er.RegistryEntryDisabler.USER, False),
        ('firmware', er.RegistryEntryDisabler.INTEGRATION, False),
    ]
    ids = []
    for key, disabler, enabled in fixtures:
        entity = registry.async_get_or_create('sensor', 'cosa', f'cosa_{entry.entry_id}_{key}',
                                              config_entry=entry, disabled_by=disabler)
        ids.append((entity.entity_id, enabled, disabler))
    enable_adaptive_sensors(hass, entry)
    for entity_id, enabled, disabler in ids:
        assert registry.async_get(entity_id).disabled_by == (None if enabled else disabler)
    enable_adaptive_sensors(hass, entry)  # Idempotent, preserves entity IDs.
    assert len(registry.entities) == 3


async def test_engine_records_actual_outcomes_and_drops_gap_pending_on_restart(context):
    hass, entry, coordinator = context
    object.__setattr__(entry, 'options', {'adaptive_mode': 'learning'})
    now = time.time()
    coordinator.data['forecast'] = {'hourly': [{'time': now+i*3600, 'temperature': 0.} for i in range(8)]}
    engine = AdaptiveEngine(hass, entry, coordinator)
    await engine.start()
    await engine._task
    engine.model = Model(.02, 1., 0., outdoor_min=-3, outdoor_max=8)
    engine.model_source = 'live'
    now = time.time()
    engine._publish(now)
    pending = copy.deepcopy(engine.predictions[0])
    # Last poll is continuous but the heating scenario changed. Still report its
    # actual error, excluding it from the conditional readiness subset.
    due = pending['due']
    engine.sample = copy.copy(engine.sample)
    from dataclasses import replace
    engine.sample = replace(engine.sample, timestamp=due-15)
    coordinator.data['endpoint']['combiState'] = 'off'
    engine._last_fit = due
    with patch('custom_components.cosa.adaptive.engine.time.time', return_value=due):
        engine.updated()
    assert len(engine.validation_records) == 1
    assert not engine.validation_records[0]['scenario_matched']
    assert engine.metrics['adaptive_validation_samples_30m'] == 1
    assert not engine.outcomes[30]
    await engine.stop()
    # The completed record and training data survive
    # Pending forecasts are dropped.
    restarted = AdaptiveEngine(hass, entry, coordinator)
    with patch('custom_components.cosa.adaptive.engine.time.time', return_value=due+15):
        await restarted.start()
        await restarted._task
    assert len(restarted.validation_records) == 1
    assert not restarted.predictions  # Insufficient windows to refit this synthetic model.
    restarted.model = engine.model
    restarted.model_source = 'live'
    restarted._publish(due+15)
    assert restarted.metrics['adaptive_validation_samples_30m'] == 1
    assert restarted.metrics['adaptive_mae_30m'] == pytest.approx(abs(engine.validation_records[0]['error']))
    assert not restarted.outcomes[30]
    await restarted.stop()


async def test_disconnected_forecast_is_not_scored_after_reconnect(context):
    from dataclasses import replace
    hass, entry, coordinator = context
    object.__setattr__(entry, 'options', {'adaptive_mode': 'learning'})
    now = time.time()
    coordinator.data['forecast'] = {'hourly': [{'time': now+i*3600, 'temperature': 0.} for i in range(8)]}
    engine = AdaptiveEngine(hass, entry, coordinator)
    await engine.start()
    await engine._task
    engine.model = Model(.02, 1., 0., outdoor_min=-3, outdoor_max=8)
    engine.model_source = 'live'
    engine._publish(time.time())
    due = engine.predictions[0]['due']
    coordinator.last_update_success = False
    engine.updated()
    coordinator.last_update_success = True
    engine.sample = replace(engine.sample, timestamp=due-15)
    engine._last_fit = due
    with patch('custom_components.cosa.adaptive.engine.time.time', return_value=due):
        engine.updated()
    assert engine.validation_records == []
    await engine.stop()
