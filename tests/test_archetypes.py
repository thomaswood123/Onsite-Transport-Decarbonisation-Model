import pandas as pd
import pytest

from onsite.outputs import archetypes as ar
from onsite.pipeline import config

CFG, BIZ = config("archetypes"), config("business_fleet")


def kinds():
    rows = [(k, "I", t, 100.0) for k in BIZ["kinds"] for t in BIZ["types"]]
    return pd.DataFrame(rows, columns=["kind", "division", "type", "vehicles"]).assign(size="none")


def moves(sites=None):
    runs = {"near": {"vehicles": 10, "ml": 1.0, "km": [1, 2, 3]},
            "far": {"vehicles": 5, "ml": 2.0, "km": [4, 5, 6]}}
    fuel = {"surface": 100.0, "underground": 50.0, "yard": 5.0, "rail": 20.0}
    return ar.build(sites or {("haul_trucks", "surface"): 40, ("wheel_loaders", "yard"): 7,
                              ("wheel_loaders", "surface"): 3, ("ug_trucks", "underground"): 4,
                              ("ug_support", "underground"): 9, ("locomotives", "rail"): 6,
                              ("road_trains", "road"): 2}, fuel, 1.5, kinds(), runs,
                    {"agriculture": 30.0, "construction": 10.0}, CFG, BIZ)


def test_every_business_vehicle_is_in_one_move():
    m = moves()
    assert m.vehicles.sum() == pytest.approx(kinds().vehicles.sum() + 71 + 15)
    assert m.move.is_unique and set(m.archetype) == set(CFG["archetypes"])


def test_machines_are_kept_by_place():
    m = moves().set_index("move").vehicles
    assert m["mine_support"] == 3
    assert m["yard_handling"] == len(BIZ["kinds"]) * 100 + 7


def test_road_distance_adds_up_to_the_national_total():
    # Only buses are split by hand, and the second group takes what the first leaves.
    m = moves().set_index("move")
    km = (m.vehicles * m.km_day * m.days).loc[["buses", "minibuses"]].sum()
    assert km == pytest.approx(len(BIZ["kinds"]) * 100 * BIZ["fuel_check"]["km"]["buses"])


def test_mine_fuel_is_shared_not_duplicated():
    m = moves().set_index("move").fuel_ml
    assert m["pit_haul"] + m["mine_support"] == pytest.approx(100)
    assert m["ug_haul"] + m["ug_crew"] < 50


def test_store_runs_split_by_distance_and_skip_very_long_hauls():
    links = pd.DataFrame({"round_trip_km": [60, 600, 3000], "round_trip_hours": [1.5, 7.5, 40],
                          "trucks_busy": [2.0, 4.0, 9.0], "diesel_kl_central": [10, 20, 99],
                          "long_haul": [False, False, True]})
    r = ar.store_runs(links, CFG)
    assert (r["near"]["vehicles"], r["far"]["vehicles"]) == (2, 4)
    assert r["near"]["km"][1] == pytest.approx(60 / 3 * 12)
