from itertools import pairwise

import pandas as pd
import pytest

from onsite.economy import business_fleet as bf
from onsite.pipeline import config

CFG = config("business_fleet")
SIZES = bf.SIZES


def test_every_industry_class_has_one_kind_and_rates_for_every_type():
    for name, v in CFG["kinds"].items():
        assert len(v["rate"]) == len(CFG["types"]), name
    codes = [4610, 4622, 5102, 6611, 6631, 111, 911, 3011, 3231, 2911, 7530, 8010, 9412]
    assert [bf.kind(c, CFG["kinds"]) for c in codes] == [
        "road_freight", "bus_operator", "courier", "car_hire", "plant_hire", "farm", "mining",
        "builder", "trades", "waste", "government", "education", "repairs"]
    spans = sorted((a, b) for k in CFG["kinds"].values() if "exclude" not in k
                   for a, b in k["anzsic"])
    assert all(x[1] < y[0] for x, y in pairwise(spans))


def test_map_labels_point_to_real_kinds_once():
    tags = [t for ts in CFG["tags"].values() for t in ts]
    assert len(tags) == len(set(tags))
    assert set(CFG["tags"]) <= {*CFG["kinds"], "none"}


@pytest.mark.parametrize("postcode,state", [("2000", "NSW"), ("2600", "ACT"), ("0800", "NT"),
                                            ("2913", "ACT"), ("9726", "QLD"), ("0000", "other")])
def test_postcode_state(postcode, state):
    assert bf.postcode_state(postcode) == state


def setup():
    classes = pd.DataFrame([("NSW", 4610, 10, 5, 2, 1, 1), ("NSW", 1111, 4, 4, 4, 2, 0),
                            ("NSW", 7530, 1, 0, 0, 0, 0), ("NSW", 4622, 0, 2, 2, 0, 0)], columns=["state", "code", *SIZES])
    row = {**dict.fromkeys(SIZES, 0.0), **{f"to_place_{s}": 0.0 for s in SIZES}}
    cov = pd.DataFrame([
        {**row, "sa2_code": "101", "division": "I", "none": 10, "1-4": 7, "5-19": 4, "20-199": 1,
         "200+": 1},
        {**row, "sa2_code": "101", "division": "C", "none": 4, "1-4": 4, "5-19": 4, "20-199": 2,
         "to_place_5-19": 1}])
    prem = pd.DataFrame({
        "site_id": list("abcde"), "name": ["Smith Haulage", "Main St Station", "X Foods",
                                           "Y Foods", "City Buses Depot"],
        "brand": None, "division": ["I", "I", "C", "C", "I"],
        "tag": ["x=y", "railway=train_station", "k=works", "k=works", "x=y"],
        "area_sqm": [None, None, 100, 400, None], "sa2_code": "101", "network": None,
        "named_site_id": None})
    stat = pd.DataFrame({"sa2_code": ["101"], "division": ["C"], "employees": ["5-19"],
                         "mb_category": ["Industrial"], "mb_code": ["m"], "businesses": [1]})
    jobs = pd.DataFrame(0.0, index=["101"], columns=list("ABCDEFGHIJKLMNOPQRS"))
    jobs["O"] = 1000.0
    census = pd.DataFrame({"postcode": "2000", "no_vehicles": 1000.0, "servo_class": [
        "lcv", "light_rigid", "heavy_rigid", "articulated", "light_bus", "heavy_bus",
        "passenger"]})
    return classes, cov, prem, stat, jobs, census


def test_vehicles_add_to_the_controls_and_nothing_is_lost():
    held = {"articulated_trucks": pd.Series({"NSW": 100.0}), "forklifts": pd.Series({"NSW": 50.0})}
    out = bf.build(*setup(), held, CFG, ["E", "I", "M", "N"])
    total = out["where"].sum(axis=1)
    assert total["light_commercials"] == pytest.approx(590)
    assert total["rigid_trucks"] == pytest.approx(2000)
    assert total["articulated_trucks"] == pytest.approx(900)   # less those counted elsewhere
    assert total["forklifts"] == pytest.approx(CFG["controls"]["forklifts"]["total"] - 50)
    assert (out["where"] >= -1e-9).all().all()


def test_the_right_premises_get_the_vehicles():
    s = bf.build(*setup(), {}, CFG, ["E", "I", "M", "N"])["sites"].set_index("site_id")
    assert s.kind["a"] == "road_freight" and s.kind["e"] == "bus_operator"
    assert s.loc["b", CFG["types"]].sum() == 0                 # a railway station runs none
    assert s.rigid_trucks["a"] > s.rigid_trucks["e"] and s.buses["e"] > s.buses["a"]
    assert s.rigid_trucks["d"] >= s.rigid_trucks["c"]          # the bigger factory


def test_sites_are_capped_and_the_rest_is_reported():
    p = pd.DataFrame({"sa2_code": ["1", "1"], "division": ["C", "C"]})
    w = pd.DataFrame({"cars": [1.0, 1.0]})
    room = pd.DataFrame({"cars": [2.0, 50.0]})
    want = pd.DataFrame({"cars": [60.0]}, index=pd.MultiIndex.from_tuples(
        [("1", "C")], names=["sa2_code", "division"]))
    got, left = bf.share_out(want, p, w, room, "sa2_code")
    assert got.cars.tolist() == [2, 50] and left.cars.sum() == pytest.approx(8)


def test_fuel_check_moves_travel_between_industries_but_keeps_the_total():
    k = pd.DataFrame({"kind": ["road_freight", "farm"], "division": ["I", "A"], "size": "none",
                      "type": "rigid_trucks", "vehicles": [100.0, 100.0], "businesses": 1.0})
    f = CFG["fuel_check"]
    pj = bf.road_fuel_pj(k, f)
    each = f["km"]["rigid_trucks"] * f["litres"]["rigid_trucks"] / 1e5 * f["gj_per_kl"] / 1e6
    assert pj.sum() == pytest.approx(200 * each) and pj["transport"] > 3 * pj["agriculture"]
