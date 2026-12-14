"""Netatmo-inspired behaviour is local and strictly observational."""
from dataclasses import replace

import pytest

from custom_components.cosa.adaptive.forecast import Forecast
from custom_components.cosa.adaptive.regulation import coast, compare
from custom_components.cosa.adaptive.safety import ReturnObserver, control_blockers
from custom_components.cosa.adaptive.types import Model, Sample
from custom_components.cosa.adaptive.validation import decode_records, summarize

NOW = 1797033600.
ROOM = Sample(NOW, 21., 1., 21., True, True, 'schedule', 'home', 'closed',
              (0., 'fixture', .2, .1, True, 0))
MODEL = Model(.02, 1., 0., .5)
WEATHER = Forecast({'hourly': [{'time': NOW+i*3600, 'temperature': 1.} for i in range(4)]}, NOW)


def test_simulated_comparison_and_dwell():
    result = compare(MODEL, WEATHER, NOW, ROOM, 1., .2)
    assert result['control_allowed'] is False
    for key in ('pid', 'hysteresis'):
        assert 0 <= result[key]['starts'] <= 6
        assert 0 <= result[key]['request_minutes'] <= 120
    assert result['pid'] != result['hysteresis']
    assert compare(replace(MODEL, kind='rate_baseline'), WEATHER, NOW, ROOM, 1., .2) is None
    assert compare(MODEL, WEATHER, NOW+7201, ROOM, 1., .2) is None


def test_inertia_can_cover_setback_but_not_a_rising_target():
    end = NOW + 31 * 60
    result = coast(MODEL, WEATHER, NOW, ROOM, .7, end, 17, .15)
    assert result['stop'] == NOW and not result['control_allowed']
    assert abs(result['predicted'] - 21.) <= .15
    assert coast(MODEL, WEATHER, NOW, ROOM, 0., end, 17, .15) != result
    assert coast(MODEL, WEATHER, NOW, ROOM, .7, end, 22, .15) is None
    assert coast(MODEL, WEATHER, NOW, replace(ROOM, heat=False), .7, end, 17, .15) is None


@pytest.mark.parametrize(('gap', 'target', 'status'), [
    (False, 21., 'matching_readback_at_expiry'), (False, 22., 'different_readback'),
    (True, 21., 'interrupted')])
def test_observation_never_authorizes_timer(gap, target, status):
    monitor = ReturnObserver()
    monitor.observe(ROOM, {})
    timer = {'rollbackAt': (NOW+300)*1000, 'rollback': {'mode': 'schedule', 'option': 'home'}}
    for offset in range(15, 300, 15):
        monitor.observe(replace(ROOM, timestamp=NOW+offset, mode='ventilation'), timer)
    if gap:
        monitor.gap()
    monitor.observe(replace(ROOM, timestamp=NOW+300, target=target), {})
    assert monitor.status == status
    assert 'timer_rollback_unverified' in control_blockers(ROOM)


def test_shadow_candidate_never_promotes_a_fallback():
    row = dict(issued=NOW-1800, observed=NOW, horizon=30, error=.3, baseline_error=.3,
               scenario_matched=True, family=list(ROOM.regime)+['live', 'rate_baseline'],
               coefficients=[0, 1, 0, .5], basis='persistence_model_not_better', candidate_error=-.1)
    decoded = decode_records([row, dict(row, scenario_matched=False, candidate_error=.9)], NOW)
    summary, eligible = summarize(decoded, row['family'], NOW)
    assert summary[30]['candidate_mae'] == .1
    assert summary[30]['candidate_samples'] == 1
    assert summary[30]['fallback_samples'] == 2
    assert not eligible[30]
    with pytest.raises(ValueError):
        decode_records([dict(row, candidate_error=float('nan'))], NOW)


def test_preheat_partial_interval_and_residual():
    from custom_components.cosa.adaptive.optimizer import preheat
    end = NOW + 91 * 60 + 15
    cold = preheat(MODEL, WEATHER, NOW, 21., 20., end, 21.2, q=0.)
    warm = preheat(MODEL, WEATHER, NOW, 21., 20., end, 21.2, q=1.)
    assert warm['start'] > cold['start']
    assert warm['start'] + warm['duration'] * 60 == end
    assert preheat(MODEL, WEATHER, NOW, 21., 20., end, 21.2, 5)['reason'] == 'unreachable_within_limit'
    assert preheat(MODEL, WEATHER, NOW, 21., 20., NOW+4*3600, 21.2)['reason'] == 'forecast_unavailable'
