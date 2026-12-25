import numpy as np
import pandas as pd
import pytest

from onsite import pipeline
from onsite.policy import macc


@pytest.fixture(scope="module")
def x():
    return macc.Inputs({i["name"]: i for i in pipeline.config("assumptions")}, pipeline.config("policy"))


GAS = {"price": 180.0, "ef": {2026: 0.5}, "supply": "gas"}


def step(kt, cost):
    return {"net_kt": kt, "cost_yearly_m": cost, "option": f"{kt}", "ml": kt / 2.7}


def test_present_value_factor():
    assert macc.factor(0.0, 10) == 10
    assert macc.factor(0.07, 2) == pytest.approx(1 / 1.07 + 1 / 1.07 ** 2)


def test_curve_skips_an_option_beaten_by_a_mix_of_its_neighbours():
    got = macc.envelope([step(1, 0.0), step(2, 0.5), step(3, 0.3)], 1e9)
    assert [g["option"] for g in got] == ["1", "3"]
    assert got[1]["step_per_t"] == pytest.approx(150)


def test_curve_steps_rise_in_cost_and_add_up():
    got = macc.envelope([step(1, -0.2), step(4, 0.6), step(6, 2.0)], 1e9)
    cost = [g["step_per_t"] for g in got]
    assert cost == sorted(cost)
    assert sum(g["step_kt"] for g in got) == pytest.approx(6)
    assert sum(g["step_cost_m"] for g in got) == pytest.approx(2.0)


def test_no_step_dearer_than_renewable_diesel():
    assert [g["option"] for g in macc.envelope([step(1, 0.1), step(2, 3.0)], 600)] == ["1"]


def test_renewable_diesel_cost_by_hand(x):
    v = x.v
    got = macc.clean_fuel(x, "economy", 10.0, 2035, 20)
    w = [1.07 ** -(t + 1) for t in range(15)]
    price = sum(k * x.fuel[2035 + t] for t, k in enumerate(w)) / sum(w)
    each = (price - v["diesel_price"]["central"]) / (2.71 * (1 - v["removals"]["never_zero"])) * 1000
    assert got["per_t"] == pytest.approx(each)


def test_fixed_plant_by_hand(x):
    f = x.v["fixed_plant"]
    got = macc.fixed_option(x, "economy", 1.0, 2035, 30, GAS)
    yearly = f["capital"] / macc.factor(0.07, f["life"]) + f["kwh_per_litre"] * 0.18 - (x.v["diesel_price"]["central"] - 0.537)
    assert got["per_t"] == pytest.approx(yearly / (2.71 - f["kwh_per_litre"] * 0.5) * 1000)


def test_cleaner_power_cuts_more(x):
    w = {"move": "large_mine", "ml": 50.0, "n": 60, "support_ml": 40.0, "support_n": 50, "site_ml": 95.0, "mineral": "iron", "scale": 1.0,
             "left": 30.0, "no_trolley": False}
    got = {o["option"]: o for o in macc.options(x, "economy", w, 2035, GAS)}
    assert got["convert_clean"]["net_kt"] > got["convert"]["net_kt"]
    assert got["convert"]["tail_kt"] == pytest.approx(got["convert_clean"]["tail_kt"])
    assert got["convert"]["ml"] < 90


def test_short_lives_cost_more(x):
    cost = [macc.whole_mine(x, "economy", "coal", 60, 50.0, 40.0, 50, 95.0, 2035, y, GAS)["per_t"] for y in (6, 10, 14)]
    assert cost[0] > cost[1] > cost[2]


def test_a_closing_site_gets_fuel_only(x):
    w = {"move": "large_mine", "ml": 50.0, "n": 60, "support_ml": 40.0, "support_n": 50, "site_ml": 95.0, "mineral": "coal", "scale": 1.0,
             "left": 2.0, "no_trolley": False}
    steps = macc.curve(x, "economy", w, 2035, GAS)[1]
    assert [s["option"] for s in steps] == ["renewable_diesel"]
    assert steps[0]["ml"] == pytest.approx(90)


def test_wind_and_solar_share_lowers_a_station(x):
    p = x.v["power_emissions"]
    got = macc.carbon_path(p, "gas", 0.2, 0.8, 2030)
    assert got == {2026: pytest.approx(p["station"]["gas"] * 0.8), 2030: pytest.approx(p["station"]["gas"] * 0.2)}
    assert macc.carbon_path(p, "nsw", 0.9)[2026] == p["grid"]["nsw"][2026]


def test_fixed_fuel_is_kept_apart():
    from onsite.outputs.archetypes import site_fuel
    m = pd.DataFrame({"site_id": ["a"], "mine_type": ["open_cut"], "diesel_ml": [100.0], "anzsic": ["080"], "road_rail_ml": [0.0]})
    c = pd.DataFrame({"site_id": ["a"], "site_class": [np.nan]})
    assert site_fuel(m, c, pd.Series({"a": 0.1}))["surface"] == pytest.approx(90)


def test_first_step_saves_the_most_dollars():
    # The small cut saves more for each tonne and the large one saves more money. The money wins.
    got = macc.envelope([step(0.1, -0.2), step(5, -1.0), step(7, 0.4)], 1e9)
    assert [g["option"] for g in got] == ["5", "7"]
    assert got[0]["step_per_t"] == pytest.approx(-200)


def test_an_option_that_moves_fuel_to_a_power_station_is_left_out(x):
    dirty = {"price": 100.0, "ef": {2026: 0.67}, "supply": "unknown"}
    w = {"move": "pit_haul", "ml": 10.0, "n": 23, "left": 30.0}
    steps = macc.curve(x, "economy", w, 2035, dirty)[1]
    assert "battery" not in [s["option"] for s in steps]
    assert all(s["net_kt"] >= 0.5 * s["tail_kt"] for s in steps)


def test_no_step_saves_more_than_its_fuel_is_worth(x):
    worth = x.diesel("economy", False) / x.tonnes * 1000
    for move, n in (("mine_support", 25), ("yard_handling", 4700), ("trains", 16), ("ug_haul", 34)):
        for y in (2026, 2035, 2050):
            for s in macc.curve(x, "economy", {"move": move, "ml": 10.0, "n": n, "left": 30.0}, y, GAS)[1]:
                assert s["cost_yearly_m"] / s["tail_kt"] * 1000 > -worth - x.v["transition_extras"]["ventilation_per_litre"] / x.tonnes * 1000


def test_machines_pay_for_new_batteries(x):
    a = macc.machine_option(x, "economy", "trains", "battery", 16, 10.0, 2035, 30.0, GAS)
    cheap = a["gwh"] * GAS["price"] / 1000 * macc.factor(0.07, a["years"])
    assert -a["power"] / cheap == pytest.approx(1 + 1000 * x.wear("trains") / GAS["price"])


def test_machine_numbers_follow_fuel_not_the_count():
    s = pd.DataFrame({"site_id": ["a", "b"], "move": ["yard_handling"] * 2, "ml": [1.0, 2.0], "kind": ""})
    m = pd.DataFrame({"site_id": []})
    got = macc.work(s, m, pd.Series({"a": 2040.0}), {}, {"no_trolley": [], "open_until": 2070}, pd.Series({"yard_handling": 2.0}))
    assert got.n.tolist() == [500, 1000]
    assert got.last_year.tolist() == [2040, 2070]


def test_parity_price_makes_both_choices_cost_the_same(x):
    w = {"move": "large_mine", "ml": 50.0, "n": 60, "support_ml": 40.0, "support_n": 100, "site_ml": 95.0, "mineral": "coal", "scale": 1.0,
         "left": 30.0, "no_trolley": False}
    every = pd.DataFrame([o | {"site_id": "a", "move": "large_mine", "year": 2035, "view": "economy"} for o in macc.options(x, "economy", w, 2035, GAS)])
    d = x.v["diesel_price"]["central"]
    got = macc.fuel_parity(every, d).iloc[0]
    o = every.set_index("option")
    assert (got.price - d) * o.ml.convert_clean == pytest.approx(o.cost_yearly_m.convert_clean)
    left = o.ml.convert_clean - o.ml.hybrid
    assert o.cost_yearly_m.hybrid + (got.with_hybrids - d) * left == pytest.approx(o.cost_yearly_m.convert_clean, abs=1e-6)
    assert got.with_hybrids > got.price


def test_parity_price_does_not_depend_on_diesel():
    reg = {i["name"]: i for i in pipeline.config("assumptions")}
    w = {"move": "trains", "ml": 10.0, "n": 16, "left": 30.0}
    out = []
    for p in (1.55, 2.5):
        y = macc.Inputs(macc.changed(reg, {"set": {"diesel_price": {"central": p}}}), pipeline.config("policy"))
        e = pd.DataFrame([o | {"site_id": "a", "move": "trains", "year": 2035, "view": "economy"} for o in macc.options(y, "economy", w, 2035, GAS)])
        out.append(macc.fuel_parity(e, p).iloc[0][["price", "own_power", "with_hybrids"]].astype(float).tolist())
    assert out[0] == pytest.approx(out[1])
