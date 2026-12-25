import copy
from itertools import pairwise

import numpy as np
import pandas as pd
import pytest

from onsite import pipeline
from onsite.policy import fuel, macc

V = {i["name"]: i["value"] for i in pipeline.config("assumptions")}


def test_price_starts_where_tom_set_it():
    assert fuel.price(V, 2026, 0.0)["price"] == pytest.approx(3.50)


def test_price_never_falls_as_more_is_used():
    for y in (2026, 2035, 2050):
        p = [fuel.price(V, y, q)["price"] for q in np.linspace(0, 16, 60)]
        assert all(b >= a - 1e-9 for a, b in pairwise(p))


def test_first_five_billion_litres_come_from_fats_and_the_rest_is_made_here():
    got = fuel.price(V, 2040, 8.0)
    assert got["hefa"] == pytest.approx(5.0) and got["atj"] + got["ft"] == pytest.approx(3.0) and got["short"] == 0
    assert fuel.price(V, 2040, 4.9)["atj"] == 0


def test_step_above_fats_is_the_reports_own_gap():
    c = V["fuel_costs"]
    row = c["advanced"][0]
    got = next(r for r in fuel.stack(V, 2030) if r["name"] == row["name"])["from"]
    fats = np.mean([c["hefa"][k][q] for k in ("tallow", "cooking_oil") for q in ("low", "high")])
    assert got == pytest.approx(3.50 + (row["low"] + row["high"]) / 2 * (1 - c["fall"]["atj"]) ** 5 - fats)


def test_supply_reaches_csiros_figure_in_2050():
    total = sum(r["gl"] for r in fuel.stack(V, 2050)) - V["fuel_supply"]["hefa"] + V["fuel_supply"]["hefa_domestic"]
    assert total == pytest.approx(V["clean_fuel_supply"]["all"])


def test_a_shortage_is_reported():
    assert fuel.price(V, 2028, 6.0)["short"] == pytest.approx(1.0)


def test_low_and_high_cases_sit_either_side():
    lo, mid, hi = (fuel.path(V, k).price for k in ("low", "central", "high"))
    assert (lo < mid).all() and (mid < hi).all()


def test_flat_case_puts_the_old_price_back():
    v = copy.deepcopy(V)
    v["renewable_diesel"]["case"] = "flat"
    assert set(fuel.prices(v).values()) == {3.50}


def test_dearer_fuel_lets_deeper_electric_steps_in():
    """The ceiling on the curve is renewable diesel, so a higher price can only add electric tonnes."""
    reg, policy = {i["name"]: i for i in pipeline.config("assumptions")}, pipeline.config("policy")
    w = {"move": "trains", "ml": 10.0, "n": 20, "left": 20.0}
    power, got = {"price": 120.0, "ef": {2026: 0.1}, "supply": "nsw"}, {}
    for case in ("flat", "high"):
        x = macc.Inputs(macc.changed(reg, {"set": {"renewable_diesel": {"case": case}}}), policy)
        steps = macc.curve(x, "economy", w, 2040, power)[1]
        got[case] = sum(s["step_kt"] for s in steps if s["option"] != "renewable_diesel")
    assert got["high"] >= got["flat"]


def test_site_demand_in_the_register_matches_the_net_zero_run():
    """OT-058 is read back from the model. If this fails, copy the new litres in and run paths again."""
    root = pipeline.Path("/home/claude/data") / pipeline.config("paths")["processed_dir"] / "paths_net_zero.csv"
    if not root.exists():
        pytest.skip("needs the data folder")
    d = pd.read_csv(root)
    got = d[d.run.eq("clean_fuel")].groupby("year").renewable_ml.sum() / 1000
    for y, want in V["fuel_demand"]["sites"].items():
        assert got[y] == pytest.approx(want, abs=0.35), y
