import numpy as np
import pandas as pd
import pytest

from onsite.decision import site as whole
from onsite.pipeline import assumptions, config
from onsite.policy import mines as mn

REG, CFG, POL, A = ({i["name"]: i for i in config("assumptions")}, config("mines"),
                    config("policy"), assumptions())
SHARE = config("archetypes")["truck_share_surface"]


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
    return mn.simulate(m, mn.settle(m, u, REG, SHARE, CFG, A), runs[run] | more, POL, CFG)


RATE, N = 0.10, 60


def solve(due_at, start=-1, last=24.0, works=40.0, day=0.1, support=0.0, taste=0.0, hybrid=False, trucks=50.0,
          deadline=-1, new_rule=9999):
    """One mine, one draw, round numbers. Diesel runs at 3 and is worth 1 a year, battery 1.5 and 1.4."""
    due = np.zeros((1, 1, N))
    due[0, 0, due_at] = 1.0
    one, flat = (lambda v: np.array([[float(v)]])), (lambda v: np.full((1, 1, N), float(v)))
    price = np.full((1, 1, 3, N), 1.4)
    price[:, :, 1:] = 99.0                                  # swap and hydrogen priced out
    return whole.solve(
        one(trucks), due, one(last), np.array([[[4, 4, 4]]]), one(taste), one(0), one(RATE), flat(3), flat(2.4),
        one(1), flat(1.2), np.array([[2 if hybrid else 9999]]), np.full((1, 1, 3), 1.5), price,
        np.full((1, 1, 3), 2.0), one(works), one(day), np.array([20.0, 20.0, 20.0]),
        np.full((1, 1, N), float(support)), np.array([start]), np.array([1.0]), np.array([2.0]),
        4, 0.35, 0.30, 0.04, 14, 20, 12, 0.5, 25, 10, deadline, 4, new_rule, 25)


def worth(a, b):
    """Value now of 1 a year from year index a up to but not including b."""
    return sum((1 + RATE) ** -t for t in range(a, b))


def test_business_case_by_hand_when_every_truck_is_due():
    parts = dict(zip(whole.PARTS, solve(5, start=5)[3][0, 0], strict=True))
    now, left = (1 + RATE) ** -5, worth(5, 25)
    assert parts["running"] == pytest.approx(50 * (3 - 1.5) * left)
    assert parts["trucks"] == pytest.approx(50 * (1 - 1.4) * left)
    assert parts["early"] == 0 and parts["support"] == 0
    assert parts["chargers"] == pytest.approx(-50 * 2.0 * RATE / (1 - (1 + RATE) ** -20) * left)
    assert parts["site_works"] == pytest.approx(-40 * now)
    assert parts["lost_output"] == pytest.approx(-0.1 * 50 * 20 * now)


def test_replacing_trucks_early_costs_the_years_left_in_them():
    p = dict(zip(whole.PARTS, solve(8, start=5)[3][0, 0], strict=True))     # three years left in each truck
    assert p["early"] == pytest.approx(-50 * 1.4 * worth(5, 8))
    assert p["trucks"] == pytest.approx(50 * (1 - 1.4) * worth(8, 25))
    p = dict(zip(whole.PARTS, solve(0, start=6)[3][0, 0], strict=True))     # new in year 0, scrapped in year 6
    assert p["early"] == pytest.approx(-50 * 1 * 0.7 * worth(6, 14))


def test_due_trucks_are_held_for_a_conversion_soon_after():
    p = dict(zip(whole.PARTS, solve(3, start=5)[3][0, 0], strict=True))
    assert p["trucks"] == pytest.approx(50 * ((1 - 1.4) * worth(5, 25) + (1 - 0.35) * worth(3, 5)))
    assert p["early"] == 0


def test_days_a_mine_can_bear_are_the_point_where_the_gain_is_nil():
    start, _, best, parts, bear, *_ = solve(5)
    y, days = best[0, 0], bear[0, 0]
    assert start[0, 0] == y
    before = parts[0, 0].sum() - parts[0, 0, 6]
    assert days >= before * (1 + RATE) ** y / (0.1 * 50) - 1e-9
    assert solve(5, day=0.1 * days / 20 * 0.99)[0][0, 0] >= 0 > solve(5, day=0.1 * days / 20 * 1.01)[0][0, 0]


def test_the_whole_site_converts_or_none_of_it():
    stock = solve(5)[5]
    b = stock[0, 0, 1]
    y = int(np.flatnonzero(b)[0])
    assert (b[:y] == 0).all() and b[y] == pytest.approx(25) and (b[y + 1:] == 50).all()
    assert stock[0, 0].sum(0) == pytest.approx(50)
    assert solve(5, works=4000)[0][0, 0] == -1 and solve(5, works=4000)[5][0, 0, 1].sum() == 0


def test_a_mine_that_gains_by_waiting_does_not_convert_in_the_last_year():
    start, _, best, *_ = solve(24, last=59)                # trucks fall due in the last year shown, then again
    late = solve(28, last=59)
    assert best[0, 0] == start[0, 0] and late[2][0, 0] > 24
    assert late[5][0, 0, 1].sum() == 0


def test_support_machines_count_towards_the_choice():
    assert solve(5, works=500)[0][0, 0] == -1
    assert solve(5, works=500, support=80)[0][0, 0] >= 4


def test_a_new_mine_loses_no_output():
    kept, new = solve(5, last=3, day=10), solve(5, last=60, day=10)
    assert new[0][0, 0] == -1                              # a working mine cannot bear the loss
    assert (kept[6][0, 0, 4:] == 1).all()                  # its replacement is built electric


def test_supply_queue_follows_the_s_curve():
    u = np.linspace(0.05, 0.95, 19)
    y = whole.queue(2030.0, 10.0, u)
    from onsite.decision.options import s_curve
    assert s_curve(y - 2030, 10.0)[y > 2030] == pytest.approx(u[y > 2030])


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
    assert b["bear"][0, 0] > a["bear"][0, 0]
    assert b["bear"][0, 1] == pytest.approx(a["bear"][0, 1])


def test_more_days_lost_never_speeds_a_conversion():
    u = mn.sample(table(), REG, SHARE, CFG, 200, np.random.default_rng(4))
    few, many = (mn.national(sim(r, u=u))[:, -1].mean() for r in ("short_cap", "long_cap"))
    assert few > many


def test_announced_trucks_arrive_whatever_the_cost():
    m = table(group=["Fortescue", "Small"], central=[330.0, 30.0])
    o = sim("current", m)
    assert o["battery"][0, 0, 2030 - 2026] == pytest.approx(300)
    assert sim("no_plan", m)["battery"][0, 0, 2030 - 2026] == 0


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


def test_a_deadline_makes_a_losing_mine_convert_but_spares_one_about_to_close():
    assert solve(5, works=4000.0)[0][0, 0] == -1
    assert 4 <= solve(5, works=4000.0, deadline=14)[0][0, 0] <= 14
    assert solve(5, works=4000.0, deadline=14, last=16.0)[0][0, 0] == -1


def test_a_rule_for_new_mines_makes_them_electric():
    assert solve(5, last=9.0, works=4000.0)[6][0, 0, 15] == 0
    assert solve(5, last=9.0, works=4000.0, new_rule=8)[6][0, 0, 15] == 1
