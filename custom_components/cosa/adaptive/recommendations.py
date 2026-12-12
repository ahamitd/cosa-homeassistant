"""Observed post-off peaks and conservative read-only setting suggestions."""
from statistics import median
from bisect import bisect_right


def observed_peaks(windows, events):
    changes = sorted(event["timestamp"] for event in events)
    peaks = []
    episode = []
    for previous, current in zip(windows, windows[1:]):
        if (current.timestamp - previous.timestamp != 300 or current.regime != previous.regime
                or bisect_right(changes, current.timestamp) != bisect_right(changes, previous.timestamp)):
            episode = []
            continue
        if previous.heat > .8 and current.heat < .05:
            # The transition lies inside the prior bin. Start from the first fully OFF bin.
            episode = [current]
        elif episode and current.heat < .05:
            episode.append(current)
        elif episode:
            if len(episode) >= 7:
                peaks.append(max(row.indoor for row in episode) - episode[0].indoor)
            episode = []
    return peaks[-50:]


def hysteresis_suggestion(sample, windows, events, ready):
    peaks = observed_peaks(windows, events)
    result = {'reason': 'insufficient_observed_peaks', 'count': len(peaks), 'control_allowed': False}
    if peaks:
        result['observed_inertia'] = median(peaks)
    if not ready or len(peaks) < 10 or sample.regime[3] is None:
        return result
    high = sample.regime[3]
    # One step only. No zero/narrow recommendation without cycle evidence.
    if median(peaks) >= .2 and high >= .2:
        result.update(reason='review_stop_tolerance', current_high=high,
                      suggested_high=round(high - .1, 1), persistent_setting=True)
    else:
        result['reason'] = 'keep_current_hysteresis'
    return result
