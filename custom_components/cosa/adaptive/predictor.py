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
