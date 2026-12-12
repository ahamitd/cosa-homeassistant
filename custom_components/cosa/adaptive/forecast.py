"""Candidate timestamp schema support for shadow predictions, never capability proof."""
from __future__ import annotations

from datetime import datetime
from math import isfinite


def number(value, low=-100.0, high=100.0):
    if isinstance(value, bool):
        return None
    try:
        result = float(value)
        return result if isfinite(result) and low <= result <= high else None
    except (ValueError, TypeError, OverflowError):
        return None


def timestamp(value):
    try:
        if isinstance(value, bool):
            return None
        if isinstance(value, (int, float)):
            value = float(value)
            if value > 100_000_000_000:
                value /= 1000
            return value if isfinite(value) and 946684800 <= value <= 7258118400 else None
        parsed = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
        return parsed.timestamp() if parsed.tzinfo is not None else None
    except (TypeError, ValueError, OverflowError, OSError):
        return None


class Forecast:
    """Bounded series. Retrieval time does not prove provider freshness."""

    def __init__(self, raw, received):
        self.received = received
        self.points = []
        self.reason = 'forecast_schema_unknown'
        if not isinstance(raw, dict) or raw.get('temperatureUnit') not in (None, 'C', 'celsius'):
            return
        rows = raw.get('hourly')
        if not isinstance(rows, list):
            return
        points = {}
        for row in rows[:192]:
            if not isinstance(row, dict):
                continue
            stamp = timestamp(row.get('time', row.get('timestamp')))
            temp = number(row.get('temperature'), -60, 60)
            if stamp is not None and temp is not None:
                if stamp in points and points[stamp] != temp:
                    self.reason = 'forecast_duplicate_conflict'
                    return
                points[stamp] = temp
        self.points = sorted(points.items())
        self.reason = 'forecast_schema_unverified' if self.points else self.reason

    def at(self, when):
        if not self.points or not 0 <= when - self.received <= 7200:
            # Future simulation can extend beyond retrieval age; freshness is checked at start.
            return None
        return self.interpolate(when)

    def interpolate(self, when):
        for stamp, temp in self.points:
            if stamp == when:
                return temp
        for (left, a), (right, b) in zip(self.points, self.points[1:]):
            if left <= when <= right and right - left <= 5400:
                return a + (b - a) * (when - left) / (right - left)
        return None

    def fresh(self, now):
        return 0 <= now - self.received <= 7200 and self.interpolate(now) is not None
