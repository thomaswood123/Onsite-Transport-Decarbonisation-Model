import pandas as pd
import pytest

from onsite.economy.road_fleet import census_by_sa2, output_index, project
from onsite.fleet import convert
from onsite.pipeline import config

RULES = config("fleet_rules")
RULE = {"low": 1.4, "central": 1.76, "high": 2.0}
TANAMI = {"ug_trucks": 22, "ug_loaders": 10, "ug_drills": 8, "ug_support": 150}


def site(**k):
    d = {"site_id": "a", "facility": "X", "anzsic": "0804", "mine_type": None,
         "main_activities": "", "diesel_ml_low": 5.0, "diesel_ml": 10.0, "diesel_ml_high": 15.0}
    return {**d, **k}


def run(*rows):
    e, c = convert.estimate(pd.DataFrame(rows), RULES, RULE, 23.3, 21.2, TANAMI)
    return e.set_index(["site_id", "type"]), c.set_index("site_id").site_class


@pytest.mark.parametrize("change,expected", [
    ({}, "surface"),
    ({"main_activities": "Underground gold mine"}, "underground"),
    ({"main_activities": "Open pit and underground"}, "surface"),
    ({"anzsic": "0600", "mine_type": "underground_or_mixed"}, "underground_coal"),
    ({"facility": "Cowal Gold Operations"}, "mixed"),
    ({"anzsic": "0911"}, "quarry"),
    ({"anzsic": "2611"}, "none"),
    ({"anzsic": "5212", "facility": "DP World Sydney"}, "container_port"),
    ({"anzsic": "5212"}, "bulk_port"),
    ({"anzsic": "213", "facility": "WOR01"}, "surface"),
    ({"anzsic": "1111"}, "factory"),
])
def test_site_class(change, expected):
    assert run(site(**change))[1]["a"] == expected


def test_truck_curve_goes_through_its_two_sites_then_meets_the_tested_rule():
    c = convert.TruckCurve(RULES, 23.3, RULE)
    assert 0.455 / c.per_truck(0.455) == pytest.approx(2)
    assert 23.3 / c.per_truck(23.3) == pytest.approx(16)
    assert c.per_truck(500) == 1.76


def test_reference_mine_returns_its_own_fleet():
    e, _ = run(site(main_activities="underground", diesel_ml=21.2, diesel_ml_high=22,
                    diesel_ml_low=20))
    assert {k: e.central[("a", k)] for k in TANAMI} == TANAMI


def test_ranges_are_ordered_and_small_sites_keep_one_machine():
    e, _ = run(site(), site(site_id="b", anzsic="1111", diesel_ml_low=0.001, diesel_ml=0.002,
                            diesel_ml_high=0.003), site(site_id="c", anzsic="2921"))
    assert (e.low <= e.central).all() and (e.central <= e.high).all()
    assert e.loc["b"].central.sum() == 1


def test_engine_sites_get_no_vehicles():
    assert run(site(anzsic="0700"))[0].empty


def test_mix_spends_exactly_the_site_diesel():
    m = RULES["mixes"]["factory"]
    v = convert.mix((1.0, 2.0, 3.0), m)
    assert sum(v[k][1] * m["machines"][k]["kl"] for k in v) == pytest.approx(2000)
    for name, x in RULES["mixes"].items():
        assert sum(q["share"] for q in x["machines"].values()) == pytest.approx(1), name


def test_published_counts_replace_and_minimums_only_raise():
    e, _ = run(site())
    ev = pd.DataFrame([("X", "haul_trucks", 40, "whole_fleet"), ("X", "dozers", 1, "at_least")],
                      columns=["facility", "type", "count", "basis"])
    out = convert.apply_counts(e.reset_index(), ev, {"X": "a"}, {"whole_fleet": 0.1}) \
        .set_index("type")
    assert out.central["haul_trucks"] == 40 and out.level["haul_trucks"] == "A stated"
    assert out.central["dozers"] == e.central[("a", "dozers")]
    assert out.level["dozers"] == "E indicative, stated minimum"


def test_census_counts_survive_the_move_to_sa2s_and_grow_with_recon():
    c = pd.DataFrame({"postcode": ["2000"] * 2, "servo_class": ["passenger", "articulated"],
                      "no_vehicles": [100, 10]})
    w = pd.DataFrame({"poa": ["2000"] * 4, "sa2_code": ["101", "102", "101", "102"],
                      "scheme": ["mb_count"] * 2 + ["hv_garaging"] * 2,
                      "weight": [0.5, 0.5, 0.2, 0.8]})
    b = census_by_sa2(c, w).reindex(columns=["cars", "articulated_trucks", "light_commercials",
                                             "rigid_trucks", "buses"], fill_value=0)
    assert b.cars.sum() == 100 and b.articulated_trucks["102"] == 8
    r = pd.DataFrame([(101, i, y, v) for i in (241, 242, 289, 290, 291)
                      for y, v in ((2026, 10), (2031, 20))],
                     columns=["SA2_CODE21", "item", "year", "value"])
    p = project(b, r, 2026)
    # SA2 102 is not in Recon, so it takes its state's growth.
    assert p[p.type.eq("cars") & p.year.eq(2031)].vehicles.tolist() == [100, 100]


def test_iron_ore_growth_is_kept_apart():
    o = pd.DataFrame({"measure": "Output by IOIG", "region": "WA", "year": [2026, 2031] * 2,
                      "category": ["0801 Iron"] * 2 + ["0802 Other"] * 2, "value": [1, 3, 2, 2]})
    g = output_index(o, 2026).set_index(["industry", "year"])["index"]
    assert g["0801", 2031] == 3 and g["08", 2031] == 1
