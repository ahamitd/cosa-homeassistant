"""Conditional predictions. Future heat requests are scenarios, not measurements."""
from math import isfinite

from .thermal_model import advance


def simulate(model, forecast, now, indoor, heat, minutes=120, target=None, q=None):
    if not forecast.fresh(now) or not 0 <= minutes <= 360:
        return {}, None
    q = float(heat) if q is None else q
    values, eta = {}, 0 if target is not None and indoor >= target else None
    for minute in range(5, minutes + 1, 5):
        outdoor = forecast.interpolate(now + (minute - 2.5) * 60)
        if outdoor is None:
            break
        demand = heat(minute) if callable(heat) else heat
        indoor, q = advance(model, indoor, outdoor, float(demand), 1/12, q)
        if not isfinite(indoor) or not -20 <= indoor <= 60:
            break
        values[minute] = indoor
        if eta is None and target is not None and indoor >= target:
            eta = minute
    return values, eta


def _initial_predictions(model, values, indoor):
    """For an unidentified heat-loss model, disclose per-horizon persistence fallbacks."""
    basis = {minute: 'conditional_model' for minute in values}
    if model.kind != 'rate_baseline':
        return values, basis
    result = dict(values)
    for horizon in (15, 30, 60, 120):
        if horizon not in values:
            continue
        metric = 30 if horizon == 15 else horizon
        error = model.mae30 if metric == 30 else model.mae60 if metric == 60 else None
        baseline = model.baseline30 if metric == 30 else model.baseline60 if metric == 60 else None
        if error is None or baseline is None or error >= baseline:
            result[horizon] = indoor
            basis[horizon] = 'persistence_model_not_better'
        else:
            basis[horizon] = 'rate_model_15m_unvalidated' if horizon == 15 else 'conditional_rate_model'
    return result, basis


def choose_baseline_predictions(model, values, indoor, summaries=None):
    """Select each horizon using only observations completed before this forecast."""
    result, basis = _initial_predictions(model, dict(values), indoor)
    for horizon in (30, 60):
        if horizon not in values:
            continue
        choice = (summaries or {}).get(horizon, {}).get('comparison')
        if choice == 'persistence':
            result[horizon] = indoor
            basis[horizon] = 'persistence_model_not_better'
        elif choice == 'model':
            result[horizon] = values[horizon]
            basis[horizon] = 'conditional_model' if model.kind == 'rc' else 'conditional_rate_model'
    return result, basis
