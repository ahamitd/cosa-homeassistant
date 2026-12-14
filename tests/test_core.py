from dataclasses import replace
from datetime import datetime, timezone
from math import sin

import pytest

from custom_components.cosa.adaptive.collector import Collector
from custom_components.cosa.adaptive.forecast import Forecast, number, timestamp
from custom_components.cosa.adaptive.habits import suggestions
from custom_components.cosa.adaptive.normalize import normalize, setting
from custom_components.cosa.adaptive.optimizer import preheat
from custom_components.cosa.adaptive.predictor import simulate
from custom_components.cosa.adaptive.schedule import parse_plan, next_transition
from custom_components.cosa.adaptive.storage import decode, namespace, MAX_WINDOWS
from custom_components.cosa.adaptive.thermal_model import advance, train, solve
from custom_components.cosa.adaptive.types import Model, Sample, Window

NOW = 1797033600.0
REGIME = (0.0, 'synthetic', .1, .2, True)


def forecast(outdoor=6):
    return Forecast({'hourly': [{'time': NOW + i * 3600, 'temperature': outdoor} for i in range(8)]}, NOW)


def sample(when, heat=True):
    return Sample(when, 22., 6., 24., heat, True, 'schedule', 'home', 'closed', REGIME)


@pytest.mark.parametrize('value', [None, True, 'nan', 'inf', {}, [], 500])
def test_invalid_numbers(value):
    assert number(value) is None


def test_zero_and_raw_unknowns():
    assert number('0.0') == 0
    assert setting({'pidWindowHigh': 0., 'combiSettings': {'pidWindowHigh': 0}}, 'pidWindowHigh') == (0, False)
    raw = {'endpoint': {'temperature': 22, 'option': 'home', 'homeTemperature': 24,
                        'targetTemperature': 23, 'device': {}, 'mode': 'schedule'}}
    row = normalize(raw, NOW, forecast())
    assert row.heat is None and row.connected is None and row.window == 'unknown'
    assert not row.usable and 'target_conflict' in row.flags


def test_forecast_utc_units_and_bounds():
    assert timestamp(NOW * 1000) == NOW
    assert timestamp('2026-12-12T00:00:00') is None
    series = Forecast({'hourly': [{'time': NOW + 3600, 'temperature': -3},
                                  {'time': NOW, 'temperature': 6}]}, NOW)
    assert series.interpolate(NOW + 1800) == 1.5
    assert series.interpolate(NOW - 1) is None
    assert not series.fresh(NOW + 8000)
    assert not Forecast({'temperatureUnit': 'F', 'hourly': []}, NOW).points
    duplicate = Forecast({'hourly': [{'time': NOW, 'temperature': 1}, {'time': NOW, 'temperature': 2}]}, NOW)
    assert duplicate.points == []


def test_time_weighted_windows_and_duplicate():
    collector = Collector()
    rows = []
    start = NOW // 300 * 300
    for second in range(0, 301, 15):
        rows.extend(collector.push(sample(start + second, second < 150)))
    assert len(rows) == 1 and rows[0].heat == .5 and rows[0].coverage == 1
    assert collector.push(sample(start + 300)) == []


def test_gaps_and_unknown_do_not_become_off():
    collector = Collector()
    rows = []
    for second in list(range(0, 121, 15)) + list(range(240, 301, 15)):
        rows.extend(collector.push(sample(NOW // 300 * 300 + second)))
    assert not rows
    assert not replace(sample(NOW), heat=None).usable
    assert not replace(sample(NOW), connected=False).usable
    assert not replace(sample(NOW), mode='turbo').usable
    assert not replace(sample(NOW), profile='frozen').usable


def synthetic(tau=0, days=12):
    actual = Model(.025, 1.7, .08, tau)
    indoor, q = 22., 0.
    rows = []
    for i in range(288 * days):
        outdoor = 2 + 5 * sin(i / 100)
        heat = float(i % 48 < 18)
        indoor, q = advance(actual, indoor, outdoor, heat, 1/12, q)
        rows.append(Window(NOW + i * 300, indoor, outdoor, heat, 1., REGIME))
    return rows


def test_fit_physical_rc_and_holdout():
    model = train(synthetic())
    assert model is not None
    assert model.a == pytest.approx(.025, abs=.003)
    assert model.b == pytest.approx(1.7, abs=.04)
    assert model.mae60 < .03 and model.mae60 < model.baseline60
    assert model.n60 > 20 and model.ready


def test_inertia_improves_validation_and_post_off_rise():
    model = train(synthetic(.5))
    assert model.tau == .5
    temperature, q = advance(model, 22, 6, 0, 1/12, 1.)
    assert temperature > 22 and q > 0
    assert model.mae60 < .1


def test_no_model_without_excitation_and_regime_reset():
    assert train([]) is None
    rows = synthetic(days=3)
    rows[-1] = replace(rows[-1], regime=(1., 'new', 0., 0., True))
    assert train(rows) is None
    assert solve([[0]*3 for _ in range(3)], [0]*3) is None


def test_eta_cold_warm_and_unreachable():
    model = Model(.02, 1., 0)
    _, cold = simulate(model, forecast(-3), NOW, 22., 1., 360, 24.)
    _, warm = simulate(model, forecast(6), NOW, 22., 1., 360, 24.)
    assert cold > warm
    assert 240 <= cold <= 260 and 180 <= warm <= 190
    _, impossible = simulate(Model(.1, .1, 0), forecast(-3), NOW, 22, 1., 360, 24)
    assert impossible is None
    assert simulate(model, Forecast({}, NOW), NOW, 22, 1., 60) == ({}, None)


def test_dynamic_hourly_and_preheat():
    model = Model(.02, 1., 0)
    cold = preheat(model, forecast(-3), NOW, 22, 21, NOW+180*60, 23, 180)
    warm = preheat(model, forecast(6), NOW, 22, 21, NOW+180*60, 23, 180)
    assert cold['start'] < warm['start']
    assert not cold['control_allowed']
    dynamic = Forecast({'hourly': [{'time': NOW+i*3600, 'temperature': 6-i*2} for i in range(7)]}, NOW)
    first, _ = simulate(model, dynamic, NOW, 22, 1., 120)
    second, _ = simulate(model, forecast(6), NOW, 22, 1., 120)
    assert first[120] < second[120]


def test_local_schedule_midnight_dst():
    plan = parse_plan('0 07:00 home\n6 23:00 sleep')
    now = datetime(2026, 12, 13, 23, 30, tzinfo=timezone.utc).timestamp()
    next_time, profile = next_transition(plan, now, 'Europe/Istanbul')
    assert profile == 'home'
    assert datetime.fromtimestamp(next_time, timezone.utc).hour == 4
    # Berlin spring gap 02:30 Sunday is skipped, not shifted silently.
    gap_plan = parse_plan('6 02:30 home')
    start = datetime(2026, 3, 29, 0, tzinfo=timezone.utc).timestamp()
    assert next_transition(gap_plan, start, 'Europe/Berlin')[0] - start > 6 * 86400
    fall = datetime(2026, 10, 25, 1, 0, tzinfo=timezone.utc).timestamp()
    assert next_transition(gap_plan, fall, 'Europe/Berlin')[0] - fall > 6 * 86400


@pytest.mark.parametrize('text', ['7 07:00 home', '1 24:00 home', '1 07:00 frozen', '1 07:00 home\n1 07:00 sleep', 'broken'])
def test_bad_plan(text):
    with pytest.raises(ValueError):
        parse_plan(text)


def test_habits_exclude_unknown_ai_and_schedule():
    events = [{'timestamp': NOW-i*7*86400, 'profile': 'home', 'source': 'user_ha', 'confirmed': True} for i in range(4)]
    assert suggestions(events, 'Europe/Istanbul', NOW)[0]['count'] == 4
    for source in ('ai', 'external_unknown', 'schedule'):
        assert suggestions([{**event, 'source': source} for event in events], 'Europe/Istanbul', NOW) == []


def test_corrupt_storage_never_loaded():
    with pytest.raises(ValueError):
        decode({'schema': 2}, NOW, 90)
    with pytest.raises(ValueError):
        decode({'schema': 1, 'windows': [None] * (MAX_WINDOWS+1)}, NOW, 90)
    class Entry:
        entry_id = 'entry'
        data = {'email': 'synthetic@example.invalid', 'endpoint_id': 'fixture'}
    first = namespace(Entry())
    assert 'synthetic' not in first and 'fixture' not in first
    Entry.data = {**Entry.data, 'endpoint_id': 'other'}
    assert namespace(Entry()) != first
