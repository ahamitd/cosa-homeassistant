"""Exercise the beta experience with and without previous validation data."""
from dataclasses import replace
import json
from pathlib import Path
import time
from unittest.mock import patch

import pytest

from custom_components.cosa.adaptive.beta import summary
from custom_components.cosa.adaptive.engine import AdaptiveEngine
from custom_components.cosa.adaptive.predictor import choose_baseline_predictions
from custom_components.cosa.adaptive.types import Model, Window
from custom_components.cosa.adaptive.validation import summarize
from custom_components.cosa.sensor import adaptive_sensors
from test_validation import record
from test_core import NOW


def series(n, horizon=30, error=.4, baseline=.2):
    return [record(NOW - i * 300, horizon, error=error, baseline=baseline) for i in range(n)]


@pytest.mark.parametrize(('n', 'choice'), [(19, 'collecting'), (20, 'persistence'), (48, 'persistence')])
def test_cutoff_and_legacy_model_errors(n, choice):
    rows = series(n)
    stats, _ = summarize(rows, rows[0]['family'], NOW)
    assert stats[30]['comparison'] == choice
    assert stats[30]['comparison_samples'] == min(40, n)
    assert stats[30]['candidate_samples'] == 0


def test_comparisons_exclude_gaps_unmatched_and_old_fallbacks():
    rows = series(19)
    rows += [dict(rows[0], scenario_matched=False, candidate_error=.1),
             dict(rows[0], basis='persistence_model_not_better'), record(NOW+300), record(NOW-8*86400)]
    stats, _ = summarize(rows, rows[0]['family'], NOW)
    assert stats[30]['comparison_samples'] == 19
    assert stats[30]['comparison'] == 'collecting'


def test_each_horizon_decides_separately_and_preserves_raw_candidate():
    rows = series(20, error=.2) + series(20, 60, error=.1)
    stats, _ = summarize(rows, rows[0]['family'], NOW)
    raw = {15: 21.1, 30: 21.2, 60: 21.4, 120: 21.8}
    values, basis = choose_baseline_predictions(Model(.03, 1, 0), raw, 21, stats)
    assert values == {**raw, 30: 21} and raw[30] == 21.2
    assert basis[30] == 'persistence_model_not_better' and basis[60] == 'conditional_model'


def test_shadow_recovery_does_not_grant_readiness():
    rows = series(60)
    recent = [dict(r, basis='persistence_model_not_better', candidate_error=.05) for r in rows[:40]]
    stats, eligible = summarize(rows[40:] + recent, rows[0]['family'], NOW)
    assert stats[30]['comparison'] == 'model'
    assert stats[30]['comparison_mae'] == .05
    assert stats[30]['mae'] == .4 and len(eligible[30]) == 20
    rate = Model(0, 1, 0, kind='rate_baseline')
    values, basis = choose_baseline_predictions(rate, {30: 22.3}, 22., stats)
    assert values[30] == 22.3 and basis[30] == 'conditional_rate_model'


async def test_b8_upgrade_pilot_summary_and_predictions(context):
    hass, entry, coordinator = context
    object.__setattr__(entry, 'options', {'adaptive_mode': 'learning', 'adaptive_early_stop': True})
    now = time.time()
    coordinator.data['forecast'] = {'hourly': [{'time': now+i*3600, 'temperature': 0} for i in range(8)]}
    engine = coordinator.adaptive = AdaptiveEngine(hass, entry, coordinator)
    await engine.start()
    await engine._task
    engine.model = Model(.02, 1., 0., outdoor_min=-2, outdoor_max=8, ready=True)
    engine.model_source = 'live'
    engine.validation_records = [record(now-i*300, h, error=e, baseline=b, regime=engine.sample.regime)
                                 for h, n, e, b in ((30, 37, -.187, .105), (60, 24, -.425, .212)) for i in range(n)]
    engine._publish(time.time())
    assert engine.metrics['adaptive_last_decision'] == 'fallback_both'
    assert engine.metrics['adaptive_status'] == 'degraded'
    assert engine.preview is None and not engine.plan
    assert all(p['value'] == 22 and p['candidate'] != 22 for p in engine.predictions)
    report = summary(engine)
    assert report['60min']['source'] == 'persistence'
    assert report['30min']['comparison_samples'] == 37
    assert report['60min']['mae'] == .425
    sensors = {s.translation_key: s for s in adaptive_sensors(coordinator, entry)}
    assert sensors['adaptive_prediction_30m'].extra_state_attributes['scenario'] == 'constant_temperature'
    assert sensors['adaptive_observed_24h'].native_value == 0
    for lang in ['strings', 'translations/tr', 'translations/en']:
        labels = json.loads(Path('custom_components/cosa', lang+'.json').read_text())['entity']['sensor']
        assert set(sensors['adaptive_last_decision'].options) == set(labels['adaptive_last_decision']['state'])
        assert not set(sensors) - set(labels)
    coordinator.last_update_success = False
    engine.updated()
    assert summary(engine)['30min']['source'] == 'unavailable'
    await engine.stop()


async def test_restart_with_changed_settings_excludes_old_fit(context):
    hass, entry, coordinator = context
    object.__setattr__(entry, 'options', {'adaptive_mode': 'learning'})
    engine = AdaptiveEngine(hass, entry, coordinator)
    now = time.time()
    old = Window(now-300, 22, 5, .5, 1, (1., 'old', .2, .1, True, 0))
    await engine.storage.save(engine.storage.payload([old], [], []))
    with patch('custom_components.cosa.adaptive.engine.fit_initial', return_value=(None, None)) as fit:
        await engine.start()
        await engine._task
        assert fit.call_args.args[0] == []
    assert engine.windows == [old]
    assert engine.sample.regime != old.regime
    assert replace(engine.sample, timestamp=now).regime[-1] > 0
    await engine.stop()
