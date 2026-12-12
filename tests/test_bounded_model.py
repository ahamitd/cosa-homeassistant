from dataclasses import replace
from math import sin

import pytest

from custom_components.cosa.adaptive.thermal_model import bounded_solve, fit, train, estimate_heat_state
from custom_components.cosa.adaptive.types import Model, Window
from custom_components.cosa.adaptive.predictor import choose_baseline_predictions

REGIME = (0., 'synthetic', .1, .2, True)


def test_bound_is_refitted_not_clipped_or_sign_flipped():
    matrix = [[2., 1., 0.], [1., 2., 0.], [0., 0., 1.]]
    values, constrained = bounded_solve(matrix, [-1., 1., 0.])
    assert constrained
    assert values == pytest.approx([0., .5, 0.])


def test_confounded_loss_produces_explicit_rate_baseline_not_ready_rc():
    temperature = 22.
    rows = []
    for i in range(288*10):
        heat = float(i % 48 < 24)
        weather = 6.+3*sin(i/100)
        temperature += (-.01*(weather-temperature)+.6*heat-.46)/12
        rows.append(Window(1797033600.+i*300, temperature, weather, heat, 1., REGIME))
    model = train(rows)
    assert model is not None
    assert model.kind == 'rate_baseline' and model.constrained
    assert model.a == 0. and model.b > 0
    assert not model.ready  # Even ten days cannot certify an unidentified heat-loss model.


def test_constant_request_or_constant_temperature_has_no_heating_model():
    rows = [Window(1797033600.+i*300, 22., 6., float(i % 24 < 12), 1., REGIME) for i in range(300)]
    assert fit(rows, 0) is None
    assert fit([replace(row, heat=1.) for row in rows], 0) is None


def test_persistence_used_at_horizons_where_rate_model_is_worse():
    model = Model(0., .8, -.5, 1., mae30=.19, baseline30=.22,
                  mae60=.35, baseline60=.34, kind='rate_baseline', constrained=True)
    values, basis = choose_baseline_predictions(model, {15:22.1,30:22.2,60:22.4,120:22.8},22.)
    assert values[30] == 22.2 and basis[30] == 'conditional_rate_model'
    assert values[60] == values[120] == 22.
    assert basis[60] == 'persistence_model_not_better'
    assert basis[15] == 'rate_model_15m_unvalidated'


def test_inertia_starts_from_existing_heat_history():
    model = Model(.02, 1., 0., .5)
    rows = [Window(i*300.,22.,6.,1.,1.,REGIME) for i in range(48)]
    rows += [Window(i*300.,22.,6.,0.,1.,REGIME) for i in range(48,51)]
    assert estimate_heat_state(model, rows) == pytest.approx(.60653066, abs=.001)
