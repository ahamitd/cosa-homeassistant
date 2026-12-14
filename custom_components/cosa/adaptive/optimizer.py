"""Bounded shadow candidate search; never turns turbo/ventilation into control."""
from .predictor import simulate
from .thermal_model import advance


def preheat(model, forecast, now, indoor, current_target, target_time, target, max_minutes=180, q=0.):
    horizon = (target_time - now) / 60
    if target <= indoor:
        return {'reason': 'target_already_reached'}
    if not 5 <= horizon <= 360:
        return {'reason': 'outside_planning_horizon'}
    if current_target is None or target <= current_target:
        return {'reason': 'no_upward_transition'}
    # Waiting scenario: request stays OFF. This is explicitly a conservative preview;
    # native Cosa thermostat switching is unknown, so it cannot authorize commands.
    if not forecast.fresh(now):
        return {'reason': 'forecast_unavailable', 'control_allowed': False}
    # Work back from the exact transition. Account for a partial first interval.
    steps = []
    end = horizon
    while end > 0:
        start = max(0., end - 5)
        outdoor = forecast.interpolate(now + (start + end) * 30)
        if outdoor is None:
            return {'reason': 'forecast_unavailable', 'control_allowed': False}
        steps.append((start, end, outdoor))
        end = start
    for start, _, _ in steps:
        if horizon - start > max_minutes:
            break
        endpoint, residual = indoor, q
        for left, right, outdoor in reversed(steps):
            endpoint, residual = advance(model, endpoint, outdoor, float(left >= start),
                                         (right - left) / 60, residual)
        if endpoint >= target:
            return {'reason': 'shadow_preheat', 'start': now + start * 60,
                    'comfort': target_time, 'target': target,
                    'duration': horizon - start, 'predicted': endpoint,
                    'scenario': 'off_while_waiting_then_continuous_heat',
                    'expires': now + 300, 'control_allowed': False}
    return {'reason': 'unreachable_within_limit', 'control_allowed': False}


def mpc_preview(model, forecast, now, indoor, target, tolerance=.2, strategy='balanced', q=0.):
    """Compare bounded continuous-heat-then-off scenarios, never native device promises."""
    weights = {'comfort': (10., .1), 'balanced': (5., .5), 'eco': (5., 1.)}
    comfort_weight, runtime_weight = weights.get(strategy, weights['balanced'])
    best = None
    for stop in range(0, 121, 10):
        values, _ = simulate(model, forecast, now, indoor, lambda minute: minute <= stop, 120, q=q)
        if len(values) != 24:
            continue
        discomfort = sum(max(0., abs(value - target) - tolerance) ** 2 / 12 for value in values.values())
        score = comfort_weight * discomfort + runtime_weight * stop / 60 + (.1 if stop else 0.)
        candidate = {'stop_after_minutes': stop, 'score': score, 'heat_request_hours': stop/60,
                     'control_allowed': False, 'scenario': 'continuous_heat_then_off'}
        if best is None or score < best['score']:
            best = candidate
    return best
