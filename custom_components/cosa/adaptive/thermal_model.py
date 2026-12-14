"""Small bounded ridge fits with time-ordered validation and optional inertia."""
from __future__ import annotations

from dataclasses import replace
from math import exp, isfinite
from itertools import product
from statistics import mean

from .types import Model


def advance(model, indoor, outdoor, heat, dt, q):
    if model.tau:
        decay = exp(-dt / model.tau)
        average = heat + (q - heat) * model.tau / dt * (1 - decay)
        q = heat + (q - heat) * decay
    else:
        average = q = heat
    return indoor + dt * (model.a * (outdoor - indoor) + model.b * average + model.c), q


def solve(matrix, vector):
    rows = [list(row) + [value] for row, value in zip(matrix, vector)]
    size = len(vector)
    for col in range(size):
        pivot = max(range(col, size), key=lambda i: abs(rows[i][col]))
        rows[col], rows[pivot] = rows[pivot], rows[col]
        divisor = rows[col][col]
        if abs(divisor) < 1e-10:
            return None
        rows[col] = [v / divisor for v in rows[col]]
        for i in range(size):
            if i != col:
                factor = rows[i][col]
                rows[i] = [a - factor * b for a, b in zip(rows[i], rows[col])]
    return [rows[i][size] for i in range(size)]



def bounded_solve(matrix, vector):
    """Exact small box-constrained ridge optimum via all 27 active sets.

    Refit free coefficients when a bound is active; never flip signs or clip an
    unconstrained answer without solving the coupled problem again.
    """
    bounds = ((0., 1.), (0., 15.), (-3., 3.))
    best = None
    for states in product(('free', 'low', 'high'), repeat=3):
        free = [i for i, state in enumerate(states) if state == 'free']
        fixed = [i for i in range(3) if i not in free]
        values = [0.] * 3
        for i in fixed:
            values[i] = bounds[i][0 if states[i] == 'low' else 1]
        if free:
            submatrix = [[matrix[i][j] for j in free] for i in free]
            rhs = [vector[i]-sum(matrix[i][j]*values[j] for j in fixed) for i in free]
            solution = solve(submatrix, rhs)
            if solution is None:
                continue
            for i, value in zip(free, solution):
                values[i] = value
        if any(not isfinite(value) or not bounds[i][0]-1e-8 <= value <= bounds[i][1]+1e-8
               for i, value in enumerate(values)):
            continue
        values = [min(bounds[i][1], max(bounds[i][0], value)) for i, value in enumerate(values)]
        score = sum(values[i]*matrix[i][j]*values[j] for i in range(3) for j in range(3))
        score -= 2*sum(vector[i]*values[i] for i in range(3))
        if best is None or score < best[0]:
            best = (score, values, bool(fixed))
    return (best[1], best[2]) if best else (None, False)


def fit(rows, tau):
    matrix = [[0.0] * 3 for _ in range(3)]
    vector = [0.0] * 3
    q = 0.0
    count = 0
    minimum_heat, maximum_heat = 1., 0.
    for previous, current in zip(rows, rows[1:]):
        dt = (current.timestamp - previous.timestamp) / 3600
        if not .08 <= dt <= .09 or current.regime != previous.regime:
            q = current.heat
            continue
        if tau:
            decay = exp(-dt / tau)
            h = current.heat + (q - current.heat) * tau / dt * (1 - decay)
            q = current.heat + (q - current.heat) * decay
        else:
            h = current.heat
        y = (current.indoor - previous.indoor) / dt
        if abs(y) > 5:
            continue
        x = [current.outdoor - previous.indoor, h, 1.0]
        for i in range(3):
            vector[i] += x[i] * y
            for j in range(3):
                matrix[i][j] += x[i] * x[j]
        count += 1
        minimum_heat = min(minimum_heat, current.heat)
        maximum_heat = max(maximum_heat, current.heat)
    if count < 60 or minimum_heat > .2 or maximum_heat < .8:
        return None
    for i in range(3):
        matrix[i][i] += .01
    coefficients, constrained = bounded_solve(matrix, vector)
    if coefficients is None:
        return None
    a, b, c = coefficients
    if not (all(isfinite(v) for v in coefficients) and 0 <= a <= 1 and .001 < b <= 15 and -3 <= c <= 3):
        return None
    kind = 'rate_baseline' if a <= 1e-6 else 'rc'
    return Model(a, b, c, tau, kind=kind, constrained=constrained)


def validate(model, rows, horizon):
    errors, baseline = [], []
    states = []
    q = rows[0].heat if rows else 0.0
    for index, row in enumerate(rows):
        if index and row.timestamp - rows[index - 1].timestamp == 300:
            _, q = advance(model, row.indoor, row.outdoor, row.heat, 1/12, q)
        else:
            q = row.heat
        states.append(q)
    # Disjoint origins bound cost and keep multi-step errors independent of fit.
    for start in range(24, len(rows) - horizon, horizon):
        block = rows[start:start + horizon + 1]
        if any(abs(b.timestamp - a.timestamp - 300) > 1 or a.regime != b.regime
               for a, b in zip(block, block[1:])):
            continue
        predicted, q = block[0].indoor, states[start]
        for row in block[1:]:
            predicted, q = advance(model, predicted, row.outdoor, row.heat, 1/12, q)
        errors.append(abs(predicted - block[-1].indoor))
        baseline.append(abs(block[0].indoor - block[-1].indoor))
    return (mean(errors), mean(baseline), len(errors)) if errors else (None, None, 0)


def train(windows):
    if len(windows) < 120:
        return None
    regime = windows[-1].regime
    # Never stitch across an intervening firmware/calibration regime.
    begin = len(windows) - 1
    while begin and windows[begin - 1].regime == regime:
        begin -= 1
    rows = windows[begin:][-8064:]  # Four weeks bounded fit.
    split = int(len(rows) * .7)
    candidates = []
    for tau in (0.0, .25, .5, 1.0):
        model = fit(rows[:split], tau)
        if model:
            m30, p30, n30 = validate(model, rows[split:], 6)
            m60, p60, n60 = validate(model, rows[split:], 12)
            if m30 is not None and m60 is not None:
                candidates.append(replace(model, mae30=m30, mae60=m60,
                                          baseline30=p30, baseline60=p60, n30=n30, n60=n60))
    if not candidates:
        return None
    model = min(candidates, key=lambda item: item.mae30 + item.mae60 + (.01 if item.tau else 0))
    days = len({int(row.timestamp // 86400) for row in rows})
    cycles = sum(a.heat < .2 and b.heat > .8 and b.timestamp - a.timestamp == 300
                 for a, b in zip(rows, rows[1:]))
    low, high = min(r.outdoor for r in rows), max(r.outdoor for r in rows)
    ready = (model.kind == 'rc' and not model.constrained and days >= 7 and cycles >= 20 and high - low >= 4
             and model.n30 >= 30 and model.n60 >= 20
             and model.mae30 <= .2 and model.mae60 <= .3
             and model.mae30 < model.baseline30 and model.mae60 < model.baseline60)
    # Validation uses observed heat inputs: readiness additionally requires prospective
    # scenario-matched outcomes in the engine. This flag is necessary, not sufficient.
    return replace(model, days=days, cycles=cycles, outdoor_min=low, outdoor_max=high, ready=ready)


def estimate_heat_state(model, windows):
    """Initialize inertia from already-observed request windows, not a cold start."""
    if not windows:
        return 0.
    q = windows[-144:][0].heat
    previous = None
    for row in windows[-144:]:
        if previous is not None and row.timestamp-previous.timestamp > 600:
            q = row.heat
        _, q = advance(model, row.indoor, row.outdoor, row.heat, 1/12, q)
        previous = row
    return q
