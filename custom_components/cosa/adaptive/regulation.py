"""Local simulations only. Never schedule relay transitions or mutate Cosa profiles."""
from .thermal_model import advance


def compare(model, forecast, now, sample, q, tolerance):
    """Compare a model-scaled PID with observed hysteresis under identical weather."""
    if (not sample.usable or sample.target is None or model.kind != 'rc'
            or model.a <= 0 or model.b <= 0 or not forecast.fresh(now)):
        return None
    low, high = sample.regime[2:4]
    if low is None or high is None or not (0 <= low <= 5 and 0 <= high <= 5):
        return None
    weather = [forecast.interpolate(now + 150 + step * 300) for step in range(24)]
    if any(value is None for value in weather):
        return None
    target = sample.target

    def run(pid):
        indoor, residual, on = sample.indoor, q, sample.heat
        previous = indoor
        integral = derivative = credit = 0.
        runtime = starts = elapsed = 0
        temperatures = []
        # Scale feedback by estimated heat rate and response lag (hours).
        response = max(.5, model.tau * 2)
        gain = 1 / (model.b * response)
        for outdoor in weather:
            error = target - indoor
            if pid:
                derivative = .75 * derivative + .25 * (indoor - previous) * 12
                steady = (model.a * (target - outdoor) - model.c) / model.b
                demand = steady + gain * (error - model.tau * derivative) + integral
                if 0 <= demand <= 1 or (demand > 1 and error < 0) or (demand < 0 and error > 0):
                    integral = min(.5, max(-.5, integral + gain * error / (24 * response)))
                credit += max(0., min(1., demand))
                requested = credit >= .5 and indoor < target + tolerance
            else:
                requested = error > low or (on and error >= -high)
            # Same simulated 10-minute dwell for both paths, including at origin.
            if requested != on and elapsed >= 10:
                on = requested
                starts += int(on)
                elapsed = 0
            credit = max(-1., min(1., credit - int(on)))
            elapsed += 5
            runtime += 5 * int(on)
            previous = indoor
            indoor, residual = advance(model, indoor, outdoor, float(on), 1/12, residual)
            temperatures.append(indoor)
        return {'starts': starts, 'request_minutes': runtime,
                'overshoot_c': round(max(0., max(temperatures) - target), 3),
                'mae_c': round(sum(abs(t - target) for t in temperatures) / 24, 3),
                'outside_band_minutes': 5 * sum(abs(t - target) > tolerance for t in temperatures)}

    return {'pid': run(True), 'hysteresis': run(False), 'horizon_minutes': 120,
            'assumed_dwell_minutes': 10, 'control_allowed': False,
            'scenario': 'simulated_constant_target', 'tolerance_c': tolerance}


def coast(model, forecast, now, sample, q, transition, next_target, tolerance):
    """Earliest continuous-heat cutoff preserving comfort until a scheduled setback."""
    remaining = (transition - now) / 60
    if (not sample.usable or not sample.heat or sample.target is None
            or next_target >= sample.target or not 5 <= remaining <= 120
            or model.kind != 'rc' or not forecast.fresh(now)):
        return None
    weather = []
    elapsed = 0
    while elapsed < remaining:
        step = min(5, remaining - elapsed)
        outdoor = forecast.interpolate(now + (elapsed + step / 2) * 60)
        if outdoor is None:
            return None
        weather.append((step, outdoor))
        elapsed += step
    for stop in range(len(weather)):
        indoor, residual = sample.indoor, q
        if abs(indoor - sample.target) > tolerance:
            return None
        for index, (step, outdoor) in enumerate(weather):
            indoor, residual = advance(model, indoor, outdoor, float(index < stop), step / 60, residual)
            if abs(indoor - sample.target) > tolerance:
                break
        else:
            return {'stop': now + stop * 300, 'transition': transition,
                    'predicted': indoor, 'control_allowed': False,
                    'scenario': 'heat_then_coast_until_setback'}
    return None
