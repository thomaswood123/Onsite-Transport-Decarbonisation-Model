"""Estimate facility diesel use from the published CO2, CH4 and N2O split.

Under the NGER default factors each fuel leaves a distinct gas ratio, so three published gas
totals can be solved for up to three fuels. Factors are kg CO2-e per GJ, equal to t per TJ.

NGER treats fuel in vehicles not registered for road use as stationary energy, so
"diesel_offroad" covers mobile plant AND diesel generators AND pumps. Splitting them needs
site evidence.
"""
from __future__ import annotations

import numpy as np
from scipy.optimize import nnls

OFFROAD = "diesel_offroad"
HEAVY = "diesel_rail_heavy_road"
LIGHT = "diesel_light_road"
GAS = "natural_gas"

# Simplest explanation first: a more complex mix is used only when a simpler one does not fit.
MIXES = [(OFFROAD,), (HEAVY,), (OFFROAD, HEAVY), (OFFROAD, LIGHT), (OFFROAD, GAS),
         (OFFROAD, HEAVY, GAS), (OFFROAD, LIGHT, GAS)]


def _fit(obs: dict, factors: dict, mix: tuple):
    gases = ("co2", "ch4", "n2o")
    a = np.array([[factors[f][g] / obs[g] for f in mix] for g in gases])
    x, _ = nnls(a, np.ones(3))
    return dict(zip(mix, map(float, x))), float(np.abs(a @ x - 1).max())


def solve_fuels(co2: float, ch4: float, n2o: float, factors: dict,
                good: float = 0.03, fair: float = 0.10):
    """Return ({fuel: TJ}, max relative error, 'good' | 'fair' | 'no_fit')."""
    obs = {"co2": co2, "ch4": ch4, "n2o": n2o}
    if min(obs.values()) <= 0:
        return {}, float("inf"), "no_fit"
    fits = [_fit(obs, factors, m) for m in MIXES]
    for fuels, err in fits:
        if err <= good:
            return fuels, err, "good"
    fuels, err = min(fits, key=lambda f: f[1])
    return (fuels, err, "fair") if err <= fair else ({}, err, "no_fit")


def offroad_from_n2o(co2: float, n2o: float, factors: dict) -> float:
    """TJ of off-road diesel if all N2O comes from off-road diesel, capped by reported CO2.

    For open-cut coal, where fugitive gas swamps CH4 and adds CO2 but little N2O. Overstates
    diesel where the site flares gas or runs road-registered trucks.
    """
    f = factors[OFFROAD]
    return min(n2o / f["n2o"], co2 / f["co2"])
