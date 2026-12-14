"""Bounded shadow candidate search; never turns turbo/ventilation into control."""
from .predictor import simulate
from .thermal_model import advance


def preheat(model, forecast, now, indoor, current_target, target_time, target, max_minutes=180, q=0., tolerance=.2):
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
            if endpoint > target + tolerance or (left < start and endpoint < current_target - tolerance):
                break
        else:
            if endpoint < target:
                continue
            return {'reason': 'shadow_preheat', 'start': now + start * 60,
                    'comfort': target_time, 'target': target,
                    'duration': horizon - start, 'predicted': endpoint,
                    'scenario': 'off_while_waiting_then_continuous_heat',
                    'expires': now + 300, 'control_allowed': False}
    return {'reason': 'unreachable_within_limit', 'control_allowed': False}


def mpc_preview(model, forecast, now, indoor, target, tolerance=.2, strategy='balanced', q=0.):
    """Compare bounded continuous-heat-then-off scenarios, never native device promises."""
    low, high = target - tolerance, target + tolerance
    # A cold room must reach the band as quickly as uninterrupted heating.
    full, _ = simulate(model, forecast, now, indoor, 1., 120, q=q)
    if len(full) != 24:
        return None
    recovery = 0 if indoor >= low else next((m for m, t in full.items() if t >= low), None)
    if recovery is None:
        return None
    best = None
    for stop in range(0, 121, 10):
        values, _ = simulate(model, forecast, now, indoor, lambda minute: minute <= stop, 120, q=q)
        if len(values) != 24 or any(t > high or (m >= recovery and t < low)
                                    for m, t in values.items()):
            continue
        # Only feasible trajectories compete. Economy cannot buy extra cold minutes.
        deviation = sum(abs(t - target) for t in values.values()) / 24
        score = {'comfort': deviation, 'balanced': deviation + tolerance * stop / 120,
                 'eco': stop / 120}.get(strategy, deviation)
        if best is None or score < best['score']:
            best = {'stop_after_minutes': stop, 'score': score, 'heat_request_hours': stop / 60,
                    'recovery_minutes': recovery, 'lowest_after_recovery': min(
                        t for m, t in values.items() if m >= recovery),
                    'peak': max(values.values()), 'control_allowed': False,
                    'scenario': 'continuous_heat_then_off'}
    return best
