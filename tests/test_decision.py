import pytest

from onsite.decision import engine
from onsite.pipeline import assumptions, config
from onsite.policy import levers as lv
from onsite.technology.costs import Truck, annuity, levelised

REG = {i["name"]: i for i in config("assumptions")}
POL, A = config("policy"), assumptions()
GROUP = {"BHP": 469.0, "AngloGold Ashanti": 40.0}
MINE = {**config("pilots")["pilots"]["jimblebar"], "trucks": 70.0, "ml": 60.0,
        "due": [{"trucks": "rest", "from": 2027, "to": 2040}]}


def sim(run="current", lean=None, **change):
    return lv.simulate({**MINE, **change}, lv.pick(REG, lean or {}), POL["runs"][run], POL, GROUP,
                       A, 2026, 2050).set_index("year")


def test_annuity_and_levelised_price():
    assert annuity(0.10, 14) == pytest.approx(0.13575, abs=1e-5)
    assert levelised(lambda y: 5.0, 2030, 14, 0.1) == pytest.approx(5.0)
    assert 1 < levelised(lambda y: 1.0 if y < 2035 else 2.0, 2030, 14, 0.1) < 1.5


def test_choice_is_even_at_equal_cost():
    assert engine.share(2.0, 2.0, 0.08) == pytest.approx(0.5)
    assert engine.share(1.6, 2.0, 0.08) > 0.9
    assert engine.share(2.4, 2.0, 0.08) < 0.1


def test_rollout_follows_an_s_curve():
    assert engine.limit(-1, 10) == 0 and engine.limit(5, 10) == pytest.approx(0.5)
    assert engine.limit(0, 10) < 0.02 and engine.limit(10, 10) > 0.98


def test_named_purchases_keep_their_dates():
    d = engine.due_dates([{"trucks": 62, "from": 2037, "to": 2041},
                          {"trucks": "rest", "from": 2027, "to": 2036}], 74)
    assert sum(d.values()) == pytest.approx(74)
    assert d[2037] == pytest.approx(62 / 5) and d[2030] == pytest.approx(1.2)


def test_work_is_kept_and_nothing_switches_before_trucks_are_on_sale():
    d = sim()
    assert (d.diesel_trucks + d.battery_work).to_numpy() == pytest.approx(70.0)
    assert d.battery_work.loc[:2030].sum() == 0 and d.battery_work[2050] > 0
    assert d.battery_work.is_monotonic_increasing


def test_mine_with_little_life_left_never_switches():
    d = sim(last_year=2035)
    assert d.battery_work.sum() == 0 and d.diesel_trucks[2036] == 0


@pytest.mark.parametrize("run", ["tax_cap", "carbon", "both"])
def test_levers_push_the_right_way(run):
    assert sim(run).battery_share[2045] > sim().battery_share[2045]


def test_tax_cap_only_bites_above_the_cap():
    small = {"group": "AngloGold Ashanti"}
    assert sim("tax_cap", **small).battery_share[2050] == sim(**small).battery_share[2050]


def test_tax_credit_equals_a_carbon_price_of_198_dollars():
    t = sum(A["emission_factors"]["diesel_offroad"].values()) * A["diesel_gj_per_kl"] / 1e6
    assert POL["credit"]["off_road"] / t == pytest.approx(198, abs=1)


def test_every_range_names_the_end_that_helps_battery():
    best, worst = (lv.pick(REG, {"*": s}) for s in ("for", "against"))
    p = {**MINE}
    gap = [lv.breakdown(p, v, POL["runs"]["current"], POL, GROUP, A, 2035)
           .pivot(index="part", columns="option", values="a_m").sum() for v in (best, worst)]
    assert gap[0].Battery < gap[0].Diesel and gap[1].Battery > gap[1].Diesel
    for label in lv.RANGED:      # each one, alone, must never move the gap the wrong way
        r = [sim(lean={label: s}) for s in ("against", "for")]
        assert (r[0].cost_battery - r[0].cost_diesel)[2035] >= \
            (r[1].cost_battery - r[1].cost_diesel)[2035] - 1e-9, label


def test_range_limits_battery_share():
    t = Truck(1e5, 2e5, .2, .05, .3, 0, .1, 0, 7, .1, 2.7e-3, 100)
    d = engine.run({"due": [{"trucks": "rest", "from": 2027, "to": 2033}], "trucks": 10,
                    "last_year": 2100, "available": 2026, "suitable": 0.6}, t, lambda y: .1,
                   lambda y: 5.0, lambda y: 0.0, {**REG["choice"]["value"], "rollout_years": 10}, 2026, 2050)
    assert d.battery_share.max() == pytest.approx(0.6)


def test_random_inputs_stay_inside_their_range():
    v = {"low": 1, "central": 2, "high": 5}
    assert lv.triangle(v, 0) == 1 and lv.triangle(v, 1) == 5
    assert lv.triangle(v, 0.25) == pytest.approx(2)
