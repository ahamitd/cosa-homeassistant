"""Pair observed heat requests with comfort over the same closed five-minute bins."""
from math import isfinite


class Comfort:
    def __init__(self, tolerance):
        self.tolerance = tolerance
        self.bins = {}
        self.previous = None

    def observe(self, sample):
        old, self.previous = self.previous, sample
        if (not old or not old.usable or not sample.usable or old.target is None
                or not 0 < sample.timestamp - old.timestamp <= 45
                or (old.regime, old.target, old.mode, old.profile)
                != (sample.regime, sample.target, sample.mode, sample.profile)):
            return
        # Hold the last measured state for at most one poll gap.
        delta = round(old.indoor - old.target, 6)
        index = 0 if delta < -self.tolerance else 2 if delta > self.tolerance else 1
        cursor = old.timestamp
        while cursor < sample.timestamp:
            end = (int(cursor // 300) + 1) * 300
            span = min(sample.timestamp, end) - cursor
            values = self.bins.setdefault(end, [0.] * 4)
            values[index] += span
            values[3] += span * old.heat
            cursor = min(sample.timestamp, end)

    def snapshot(self):
        return [self.tolerance, [[stamp, *v] for stamp, v in sorted(self.bins.items())[-289:]]]

    def restore(self, data, now):
        if not isinstance(data, list) or len(data) != 2 or data[0] != self.tolerance:
            return
        if not isinstance(data[1], list) or len(data[1]) > 289:
            return
        bins = {}
        for row in data[1]:
            if not isinstance(row, list) or len(row) != 5:
                return
            end, *values = row
            if (type(end) is not int or end % 300 or end > now + 300 or end in bins
                    or any(type(v) not in (int, float) or not isfinite(v) or v < 0 for v in values)
                    or not values[3] <= sum(values[:3]) + 1e-6 <= 300.00001):
                return
            if end > now - 86400:
                bins[end] = values
        self.bins = bins

    def report(self, now):
        end = int(now // 300) * 300
        self.bins = {k: v for k, v in self.bins.items() if end - 86400 < k <= end + 300}
        accepted = [v for k, v in self.bins.items() if k <= end and sum(v[:3]) >= 240]
        cold, inside, hot, heat = [sum(v[i] for v in accepted) for i in range(4)]
        observed = cold + inside + hot
        return {'observed_minutes': round(observed / 60, 1), 'tolerance_c': self.tolerance,
                'in_band_percent': round(100 * inside / observed, 1) if observed else None,
                'below_minutes': round(cold / 60, 1) if observed else None,
                'above_minutes': round(hot / 60, 1) if observed else None,
                'request_minutes': round(heat / 60, 1) if observed else None}
