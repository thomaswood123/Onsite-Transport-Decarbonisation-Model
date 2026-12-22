import numpy as np
import pandas as pd
import pytest

from onsite.decision import engine, fleet
from onsite.pipeline import assumptions, config
from onsite.policy import levers as lv
from onsite.policy import mines as mn

REG, CFG, POL, A = ({i["name"]: i for i in config("assumptions")}, config("mines"),
                    config("policy"), assumptions())
SHARE, CHOICE = config("archetypes")["truck_share_surface"], REG["choice"]["value"]


def table(**change):
    d = {"facility": ["A", "B"], "central": [70.0, 30.0], "low": [60.0, 20.0],
         "high": [90.0, 45.0], "diesel_ml": [120.0, 50.0], "group": ["BHP", "Small"],
         "over_cap": [True, False], "region": ["pilbara", "bowen_basin"],
         "buyer": ["major", "contractor"], "mineral": ["iron", "coal"], "life_low": 2060.0, "life_mid": 2060.0,
         "life_high": 2060.0}
    return pd.DataFrame(d | change)


def sim(run="current", m=None, u=None, **more):
    m = table() if m is None else m
    runs = POL["runs"] | CFG["extra_runs"]
    return mn.simulate(m, mn.settle(m, u, REG, SHARE, CFG, A), runs[run] | more, POL, CHOICE, CFG)


@pytest.mark.parametrize("run", ["current", "tax_cap", "carbon", "both"])
def test_fast_version_matches_the_one_mine_version(run):
    m, o = table(), sim(run, battery_only=True)
    v = lv.pick(REG, {})
    for i, r in enumerate(m.itertuples()):
        p = {"trucks": r.central, "ml": r.diesel_ml * SHARE["central"], "buyer": r.buyer,
             "group": r.group, "power": r.region, "safeguard": True, "mineral": r.mineral, "last_year": 2060,
             "due": [{"trucks": "rest", "from": 2027, "to": 2040}]}
        d = lv.simulate(p, v, POL["runs"][run], POL, {"BHP": 1000.0, "Small": 1.0}, A, 2026, 2050)
        assert o["battery"][0, i] == pytest.approx(d.battery_work.to_numpy(), abs=1e-6)
        assert o["cost"]["diesel"][0, i] == pytest.approx(d.cost_diesel.to_numpy(), rel=1e-9)
        assert o["cost"]["battery"][0, i] == pytest.approx(d.cost_battery.to_numpy(), rel=1e-9)
        assert o["diesel_ml"][0, i] == pytest.approx(d.diesel_ml.to_numpy(), rel=1e-6)


def test_early_replacement_matches_too():
    cost = {k: np.full((1, 1, 25), v) for k, v in
            (("diesel", 3.0), ("battery", 1.0), ("running", 2.0))}
    due = np.zeros((1, 1, 25))
    due[0, 0, 1:15] = 5.0
    c = {**CHOICE, "rollout_years": 4}
    o = fleet.run(np.array([[70.0]]), due, np.array([[2060.0]]), np.array([[2031.0]]), cost, c, 14,
                  2026, 2050)

    class Fake:
        life, extra, litres, kwh = 14, 0.0, 1.0, 1.0

        def diesel(self, y, fuel, carbon, capital=True):
            return {"x": 3.0 if capital else 2.0}

        def battery(self, price, left):
            return {"x": 1.0}
    d = engine.run({"trucks": 70.0, "due": [{"trucks": "rest", "from": 2027, "to": 2040}],
                    "last_year": 2060, "available": 2031, "suitable": 1.0}, Fake(),
                   lambda y: 0, None, None, c, 2026, 2050)
    assert o["battery"][0, 0] == pytest.approx(d.battery_work.to_numpy())
    assert d.early.sum() > 0


def test_trucks_are_never_lost_and_closed_mines_have_none():
    m = table(life_low=[2035.0, 2060.0], life_mid=[2035.0, 2060.0], life_high=[2035.0, 2060.0])
    u = mn.sample(m, REG, SHARE, CFG, 50, np.random.default_rng(3))
    o = sim("both", m, u)
    n = o["work"]
    assert min(o[k].min() for k in ("diesel", "battery", "swap", "hybrid")) > -1e-6
    assert np.ptp(n[:, 1], axis=1) == pytest.approx(0, abs=1e-6)
    assert n[:, 0, 10:] == pytest.approx(0) and (n[:, 0, :10] > 0).all()


def test_cap_reaches_only_groups_above_it():
    a, b = sim(), sim("tax_cap")
    assert b["battery"][0, 0].sum() > a["battery"][0, 0].sum()
    assert b["battery"][0, 1] == pytest.approx(a["battery"][0, 1])


def test_announced_trucks_arrive_whatever_the_cost():
    m = table(group=["Fortescue", "Small"], central=[330.0, 30.0])
    o = sim("current", m)
    assert o["battery"][0, 0, 2030 - 2026] == pytest.approx(300)
    assert sim("no_plan", m)["battery"][0, 0, 2030 - 2026] == 0


def test_holding_moves_only_the_early_trucks():
    due = np.arange(8.0)[None, None]
    out = fleet.hold(due, 4, 2026, 2030)[0, 0]
    assert out.sum() == due.sum()
    assert out[:4].sum() == 0 and out[7] == 7 + 3 and out[5] == 5 + 1


def test_owner_names_and_splits():
    assert mn.owner("BM Alliance Coal Operations Pty Limited", CFG) == {"BHP": .5, "Mitsubishi": .5}
    assert mn.owner("FMG SOLOMON PTY LTD", CFG) == {"Fortescue": 1.0}
    assert mn.owner("Some Mine Pty Ltd", CFG) == {"Some Mine Pty Ltd": 1.0}


def test_index_finds_the_input_that_drives_the_answer():
    r = np.random.default_rng(0)
    big, small, big2, small2 = (r.normal(size=(20000, 1)) for _ in range(4))
    f = lambda x, y: 3 * x + y
    a, b = f(big, small), f(big2, small2)
    assert mn.index(a, f(big, small2), b)[0] == pytest.approx(0.9, abs=0.03)
    assert mn.index(a, f(big2, small), b)[0] == pytest.approx(0.1, abs=0.03)


def test_every_input_says_how_to_pin_it_down():
    assert set(CFG["refine"]) == set(mn.INPUTS)
    assert {n for v in CFG["facts"].values() for n in v} <= set(mn.INPUTS)
