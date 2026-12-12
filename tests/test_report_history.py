"""Synthetic sparse Cosa reports; fixtures contain no owner measurements."""
from dataclasses import replace
from math import sin

from custom_components.cosa.adaptive.report_history import (
    reconstruct, merge, fit_initial, is_report, REPORT_REGIME,
)
from custom_components.cosa.adaptive.thermal_model import advance
from custom_components.cosa.adaptive.types import Model, Window

NOW = 1797033600.


def report(hours=24):
    rows = []
    indoor = 22.
    actual = Model(.025, 1.5, .05)
    previous = None
    # An observed-layout synthetic report: sparse temperatures, hourly weather,
    # paired one-second boiler transitions and explicit false pairLost flags.
    for i in range(hours*12+1):
        stamp = NOW+i*300
        outdoor = 2+5*sin(i/60)
        heat = bool(i % 36 < 18)
        if i:
            indoor, _ = advance(actual, indoor, outdoor, float(previous), 1/12, float(previous))
        if i % 2 == 0:
            rows.append({'time': stamp, 'temperature': indoor, 'targetTemperature': 25.})
        if i % 12 == 0:
            rows.append({'time': stamp, 'outsideTemperature': outdoor})
        if previous is None or heat != previous:
            rows.append({'time': stamp, 'combiStateOn': heat if previous is None else previous,
                         'pairLost': False, 'targetTemperature': 25.})
            rows.append({'time': stamp+1, 'temperature': indoor, 'combiStateOn': heat,
                         'pairLost': False, 'targetTemperature': 25.})
        previous = heat
    return {'data': rows, 'summary': {'averageTemperature': 99., 'runtimes': {'total': 999999}}}


def test_reconstruct_sparse_weather_and_boolean_events():
    windows, info = reconstruct(report(), NOW+25*3600)
    assert len(windows) > 200
    assert all(is_report(row) and row.timestamp % 300 == 0 for row in windows)
    assert all(0 <= row.heat <= 1 for row in windows)
    assert info['outdoor_observations'] == 25
    assert info['transition_pairs'] > 2
    assert not info['control_ready']
    assert info['historical_configuration'] == 'unknown'
    assert windows[0].outdoor != windows[-1].outdoor
    assert all(row.indoor != 99 for row in windows)


def test_missing_outdoor_is_not_replaced_by_summary_or_current_weather():
    raw = report()
    raw['data'] = [row for row in raw['data'] if 'outsideTemperature' not in row]
    windows, info = reconstruct(raw, NOW+25*3600)
    assert windows == [] and info['outdoor_observations'] == 0


def test_unpaired_boiler_changes_do_not_create_heat_duration():
    raw = report()
    raw['data'] = [row for row in raw['data'] if 'combiStateOn' not in row or row['time'] % 300 == 0]
    windows, info = reconstruct(raw, NOW+25*3600)
    assert windows == [] and info['transition_pairs'] == 0


def test_pair_lost_unknown_or_true_excluded():
    raw = report()
    for row in raw['data']:
        if 'combiStateOn' in row:
            row['pairLost'] = True
    windows, _ = reconstruct(raw, NOW+25*3600)
    assert windows == []


def test_temperature_gaps_and_explicit_null_break_reconstruction():
    raw = report()
    full, _ = reconstruct(raw, NOW+25*3600)
    raw['data'] = [row for row in raw['data'] if not NOW+6*3600 < row['time'] < NOW+12*3600]
    sparse, _ = reconstruct(raw, NOW+25*3600)
    assert len(sparse) < len(full)-40
    assert not any(NOW+7*3600 < row.timestamp < NOW+11*3600 for row in sparse)


def test_duplicates_and_live_source_priority():
    historical, _ = reconstruct(report(), NOW+25*3600)
    original = historical[20]
    live = replace(original, indoor=23., regime=(0., 'synthetic', .1, .2, True, 0))
    merged = merge([live], historical*2, NOW+25*3600, 90)
    assert len(merged) == len(historical)
    assert next(row for row in merged if row.timestamp == live.timestamp) == live
    assert not is_report(live)
    assert merge([], historical, NOW+100*86400, 30) == []


def test_historical_model_is_provisional_and_never_ready():
    windows, _ = reconstruct(report(hours=48), NOW+49*3600)
    model, source = fit_initial(windows, NOW+49*3600)
    assert model is not None and source == 'cosa_report_provisional'
    assert not model.ready and model.a >= 0 and model.b > 0
    assert model.mae60 is not None and model.n60 > 0
    assert fit_initial(windows, NOW+6*86400) == (None, None)


def test_no_future_samples_and_no_before_after_extrapolation():
    windows, _ = reconstruct(report(), NOW+12*3600)
    assert all(row.timestamp <= NOW+12*3600 for row in windows)
    assert all(row.timestamp >= NOW for row in windows)


def test_existing_storage_contract_accepts_report_regime():
    import json
    from custom_components.cosa.adaptive.storage import AdaptiveStorage, decode
    store = object.__new__(AdaptiveStorage)
    windows = [Window(NOW, 22, 5, .5, 1., REPORT_REGIME)]
    encoded = json.loads(json.dumps(store.payload(windows, [], [])))
    assert decode(encoded, NOW+1, 90)[0] == windows
