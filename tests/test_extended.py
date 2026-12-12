from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import MagicMock
import json
import time

import pytest

from custom_components.cosa.adaptive.history import align, bootstrap
from custom_components.cosa.adaptive.recommendations import observed_peaks, hysteresis_suggestion
from custom_components.cosa.adaptive.optimizer import mpc_preview
from custom_components.cosa.adaptive.safety import capabilities, control_blockers
from custom_components.cosa.adaptive.storage import AdaptiveStorage, decode, MAX_BYTES, MAX_WINDOWS
from custom_components.cosa.adaptive.types import Window, Model
from test_core import sample, forecast, NOW, REGIME


def test_history_does_not_align_stale_states_or_reports_summary():
    rows = align({'temperature': [(NOW, 22), (NOW+300, 22.1)],
                  'heating': [(NOW+10, True)], 'outdoor': [(NOW, 0)]})
    assert rows[0]['heating'] is True
    assert rows[1]['heating'] is None and rows[1]['outdoor'] is None


async def test_missing_recorder_is_safe():
    hass = SimpleNamespace(config=SimpleNamespace(components=set()))
    assert (await bootstrap(hass, None))['reason'] == 'recorder_unavailable'


def test_control_blockers_unknown_window_and_mock_capabilities():
    assert all(value['state'] == 'unknown' for value in capabilities().values())
    assert 'active_control_unavailable' in control_blockers(sample(NOW))
    assert 'window_state_unknown_or_open' in control_blockers(replace(sample(NOW), window='unknown'))


def test_measured_peak_and_one_step_hysteresis_suggestion():
    windows = []
    stamp = NOW
    for _ in range(12):
        for heat, temperature in [(1., 23.), (0., 23.), (0., 23.1), (0., 23.2), (0., 23.3), (0., 23.3), (0., 23.2), (0., 23.1)]:
            windows.append(Window(stamp, temperature, 0, heat, 1., REGIME))
            stamp += 300
    assert len(observed_peaks(windows, [])) == 11
    result = hysteresis_suggestion(sample(NOW), windows, [], True)
    assert result['suggested_high'] == .1 and not result['control_allowed']
    assert 'suggested_high' not in hysteresis_suggestion(sample(NOW), windows, [], False)
    events = [{'timestamp': row.timestamp, 'source': 'external_unknown'} for row in windows]
    assert observed_peaks(windows, events) == []


def test_mpc_runtime_proxy_is_not_energy_and_is_bounded():
    candidate = mpc_preview(Model(.02, 1, 0), forecast(), NOW, 22, 23)
    assert candidate is not None and not candidate['control_allowed']
    assert 0 <= candidate['heat_request_hours'] <= 2
    assert 'energy' not in candidate


def test_90_day_storage_size_roundtrip_and_retention():
    store = object.__new__(AdaptiveStorage)
    rows = [Window(NOW - (MAX_WINDOWS-i)*300, 22., 0., .5, 1., REGIME) for i in range(MAX_WINDOWS)]
    start = time.perf_counter()
    payload = store.payload(rows, [], [])
    encoded = json.dumps(payload).encode()
    assert len(encoded) < MAX_BYTES
    restored, _, _ = decode(json.loads(encoded), NOW, 30)
    assert 8600 <= len(restored) <= 8640
    assert time.perf_counter() - start < 5


def test_store_delay_not_postponed_by_every_poll():
    store = object.__new__(AdaptiveStorage)
    store._pending = False
    store.store = MagicMock()
    def callback():
        return {'schema': 1}
    for _ in range(100):
        store.schedule(callback)
    assert store.store.async_delay_save.call_count == 1
    queued = store.store.async_delay_save.call_args.args[0]
    assert queued() == {'schema': 1}
    store.schedule(callback)
    assert store.store.async_delay_save.call_count == 2


def test_restart_event_provenance_preserved_not_prediction_readiness():
    events = [{'timestamp': NOW, 'profile': 'home', 'source': 'user_ha', 'confirmed': True}]
    _, recovered, predictions = decode({'schema': 1, 'windows': [], 'events': events, 'predictions': []}, NOW, 90)
    assert recovered == events and not predictions
    with pytest.raises(ValueError):
        decode({'schema': 1, 'windows': [], 'events': [{**events[0], 'password': 'fake'}]}, NOW, 90)
