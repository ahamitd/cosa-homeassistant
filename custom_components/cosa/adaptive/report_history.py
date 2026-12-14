"""Provisional reconstruction of the observed Cosa sparse report layout.

Room/weather interpolation and persistence between matching boiler endpoints are
explicit hypotheses. They may seed read-only predictions; they NEVER certify
control readiness or supply missing past weather/configuration.
"""
from __future__ import annotations

from bisect import bisect_left, bisect_right
from dataclasses import replace

from .forecast import number, timestamp
from .types import Window

REPORT_REGIME = ('cosa_sparse_v1', None, None, None, None)
MAX_ROWS = 100_000
MAX_WINDOWS = 25920


def is_report(row):
    return row.regime == REPORT_REGIME


class Series:
    def __init__(self, points):
        self.points = sorted(points.items())
        self.times = [stamp for stamp, _ in self.points]

    def interpolate(self, stamp, max_gap):
        pos = bisect_left(self.times, stamp)
        if pos < len(self.points) and self.times[pos] == stamp:
            return self.points[pos][1]
        if not 0 < pos < len(self.points):
            return None
        (left, a), (right, b) = self.points[pos-1:pos+1]
        if a is None or b is None or right-left > max_gap:
            return None
        return a + (b-a)*(stamp-left)/(right-left)

    def step(self, stamp, max_age):
        pos = bisect_right(self.times, stamp)-1
        if pos < 0 or stamp-self.times[pos] > max_age:
            return None
        return self.points[pos][1]


def put(points, stamp, value):
    if stamp in points and points[stamp] != value:
        points[stamp] = None  # Conflicting duplicates break the interval.
    else:
        points[stamp] = value


def heat_fraction(series, start, end):
    """Integrate only between explicit valid endpoints, never past the final event."""
    left = bisect_right(series.times, start)-1
    if left < 0:
        return None
    cursor, on = start, 0.
    while cursor < end:
        if left+1 >= len(series.points):
            return None
        (a_time, a), (b_time, b) = series.points[left:left+2]
        gap = b_time-a_time
        if a is None or b is None or gap > 6*3600:
            return None
        if a != b and gap > 2:
            return None  # Only the observed one-second old/new state pairs qualify.
        stop = min(end, b_time)
        on += (stop-cursor)*a
        cursor = stop
        left += 1
    return on/(end-start)


def reconstruct(report, now, retention=90):
    rows = report.get('data') if isinstance(report, dict) else None
    info = {'source': 'cosa_report', 'reason': 'report_missing', 'raw_rows': 0,
            'imported_windows': 0, 'control_ready': False,
            'assumptions': ['linear_room_weather_interpolation', 'matching_boiler_endpoint_persistence'],
            'historical_configuration': 'unknown', 'range_request_parameters': 'unverified',
            'validation_basis': 'interpolated_report_windows_not_prospective'}
    if not isinstance(rows, list) or len(rows) > MAX_ROWS:
        return [], info
    info['raw_rows'] = len(rows)
    indoor, outdoor, heat, targets = {}, {}, {}, {}
    invalid_time = 0
    for row in rows:
        if not isinstance(row, dict):
            continue
        stamp = timestamp(row.get('time'))
        if stamp is None or not now-retention*86400 <= stamp <= now:
            invalid_time += 1
            continue
        if 'temperature' in row:
            put(indoor, stamp, number(row['temperature'], 0, 50))
        if 'outsideTemperature' in row:
            put(outdoor, stamp, number(row['outsideTemperature'], -60, 60))
        if 'targetTemperature' in row:
            put(targets, stamp, number(row['targetTemperature'], 5, 32))
        if 'combiStateOn' in row:
            # pairLost=False is required on both bounding boiler events. Missing is unknown.
            value = row['combiStateOn']
            put(heat, stamp, float(value) if type(value) is bool and row.get('pairLost') is False else None)
    ti, to, heating, target = map(Series, (indoor, outdoor, heat, targets))
    pairs = sum(a is not None and b is not None and a != b and 0 < bt-at <= 2
                for (at, a), (bt, b) in zip(heating.points, heating.points[1:]))
    info.update(indoor_observations=len(indoor), outdoor_observations=len(outdoor),
                boiler_observations=len(heat), transition_pairs=pairs, invalid_time_rows=invalid_time)
    if len(indoor) < 3 or len(outdoor) < 2 or pairs < 2:
        info['reason'] = 'insufficient_raw_report_measurements'
        return [], info
    first = max(ti.times[0], to.times[0], heating.times[0])
    last = min(ti.times[-1], to.times[-1], heating.times[-1], now)
    windows = []
    rejected = 0
    for end in range((int(first)//300+1)*300, int(last)+1, 300):
        if end-300 < first:
            continue
        start = end-300
        t0, t1 = ti.interpolate(start, 1860), ti.interpolate(end, 1860)
        weather = to.interpolate(end-150, 5400)
        fraction = heat_fraction(heating, start, end)
        target0, target1 = target.step(start, 3600), target.step(end, 3600)
        # Break on explicit missing temperatures/targets, target changes and extreme slopes.
        changes = target.times[bisect_right(target.times, start):bisect_right(target.times, end)]
        stable = target0 is not None and target0 == target1 and all(
            target.step(stamp, 3600) == target0 for stamp in changes)
        if (t0 is None or t1 is None or weather is None or fraction is None or not stable
                or abs(t1-t0)*12 > 5):
            rejected += 1
            continue
        windows.append(Window(float(end), t1, weather, fraction, 1., REPORT_REGIME))
    info.update(reason='provisional_report_windows' if windows else 'report_intervals_rejected',
                reconstructed_windows=len(windows), rejected_windows=rejected,
                observed_span_days=(max(ti.times)-min(ti.times))/86400,
                interpolation_limits_seconds={'room': 1860, 'weather': 5400, 'boiler': 21600})
    return windows[-MAX_WINDOWS:], info


def merge(existing, imported, now, retention):
    """UTC-bin dedup: live coordinator measurements always win report reconstructions."""
    points = {row.timestamp: row for row in imported if now-retention*86400 <= row.timestamp <= now}
    for row in existing:
        if not now-retention*86400 <= row.timestamp <= now:
            continue
        if row.timestamp not in points or not is_report(row):
            points[row.timestamp] = row
    return sorted(points.values(), key=lambda row: row.timestamp)[-MAX_WINDOWS:]


def fit_initial(windows, now):
    """Keep unknown historical regimes separate; prefer the fit of current live data."""
    from .thermal_model import train
    live = [row for row in windows if not is_report(row)]
    model = train(live)
    if model is not None:
        return model, 'live'
    historical = [row for row in windows if is_report(row) and now-row.timestamp <= 2*86400]
    seed = train(historical)
    if seed is None:
        return None, None
    # A historical fit is a provisional prior only; prospective control gates remain closed.
    return replace(seed, ready=False), 'cosa_report_provisional'
