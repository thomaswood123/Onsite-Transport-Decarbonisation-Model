import numpy as np
import pandas as pd
import pytest

from onsite.economy import networks, premises
from onsite.economy.roads import Roads, xy

SPEED = [60] * 10


def line_roads(codes):
    """Nodes 0-1-2-3 one km apart, plus a 5 km road straight from 3 back to 0."""
    lat = np.array([0, 0.009, 0.018, 0.027])
    return Roads([0, 1, 2, 3], [1, 2, 3, 0], [1000, 1000, 1000, 5000], codes, lat,
                 np.full(4, 150.0), SPEED)


def test_round_trip_adds_road_length():
    r = line_roads([8, 8, 8, 8])
    hours, km = r.round_trip(0, np.array([0, 2, 3]))
    assert km == pytest.approx([0, 4, 6])
    assert hours == pytest.approx([0, 4 / 60, 6 / 60])


def test_one_way_road_forces_the_long_way_home():
    r = line_roads([28, 28, 28, 28])
    assert r.round_trip(0, np.array([2]))[1] == pytest.approx([8])


def test_snap_rejects_islands():
    assert line_roads([8] * 4).snap([0.01, 5], [150, 150], 5).tolist() == [1, -1]


def test_northern_nsw_is_served_from_queensland():
    s = pd.DataFrame({"state": ["NSW", "NSW", "QLD"], "latitude": [-29.0, -33.0, -27.0]})
    qld = pd.Series({"serves": "QLD NSW"})
    nsw = pd.Series({"serves": "NSW ACT"})
    assert networks.eligible(s, qld, -31.66).tolist() == [True, False, True]
    assert networks.eligible(s, nsw, -31.66).tolist() == [False, True, False]


def test_deliveries_add_up_to_the_published_total():
    s = pd.DataFrame({"site_id": ["a", "b", "c"], "network": ["Woolworths", "Woolworths", "Coles"],
                      "small_format": [False, True, False]})
    links = pd.DataFrame({"site_id": ["a", "a", "b", "b", "c", "c"],
                          "product": ["ambient", "fresh"] * 3, "round_trip_km": 10.0,
                          "round_trip_hours": 0.5, "dc_id": "x"})
    a = {"small_store_weight": 0.5, "ambient_share": 0.4, "turnaround_hours": 1.5,
         "truck_hours_per_week": 80, "long_haul_round_trip_km": 1500,
         "litres_per_100km": {"central": 50}}
    d = networks.deliveries(s, links, 30, a).groupby("site_id").trips_per_week.sum()
    assert d.tolist() == pytest.approx([20, 10, 20])


def test_mapped_and_placed_businesses_equal_the_statistics():
    found = pd.DataFrame({"sa2_code": ["1"] * 3, "division": ["C", "C", "E"],
                          "brand": None})
    row = {"industry": "", "sa2_name": "", "none": 5, "1-4": 4, "5-19": 1, "20-199": 1, "200+": 0}
    counts = pd.DataFrame([{"division": d, "sa2_code": "1", **row, "total": 11} for d in "ACE"])
    c = premises.coverage(found, counts, ["E"]).set_index("division")
    placed = c[[f"to_place_{s}" for s in premises.SIZES]].sum(axis=1)
    assert (placed + c.found + c.home_based).tolist() == [11, 11, 11]
    assert c.loc["C", "to_place_20-199"] == 0  # the largest are taken as mapped first
    blocks = pd.DataFrame({"sa2_code": "1", "mb_code": ["m1", "m2"], "area_sqkm": [1.0, 2.0],
                           "mb_category": ["Industrial", "Primary Production"]})
    rules = {"placement": {"A": ["Primary Production"], "default": ["Industrial"]}}
    p = premises.place(c.reset_index(), blocks, rules)
    assert p.businesses.sum() == placed.sum()
    assert set(p[p.division.eq("A")].mb_code) == {"m2"}


def test_repeats_merge_only_when_the_name_matches():
    p = pd.DataFrame({"name": ["Smith Steel", "Smith  steel", "Jones"], "brand": None,
                      "lat": [-33.0] * 3, "lon": [151.0, 151.0001, 151.0], "area_sqm": [0, 9, 0]})
    assert sorted(premises.merge_repeats(p, 0.1).name) == ["Jones", "Smith  steel"]


def test_named_site_needs_the_same_industry_and_a_distinctive_word():
    named = pd.DataFrame({"site_id": ["N1"], "facility": ["Teven Quarry"], "anzsic": ["0911"],
                          "responsible_emitter": ["HOLCIM PTY LTD"],
                          "latitude": [-28.8], "longitude": [153.5]})
    p = pd.DataFrame({"name": ["Holcim Teven", "Holcim Cafe", "Teven Quarry Rd Farm"],
                      "operator": None, "division": ["B", "H", "B"], "sa2_name": "Teven",
                      "latitude": [-28.8] * 3, "longitude": [153.5] * 3})
    got = premises.link_named(p, named, 1.5, 40)
    assert got.iloc[0] == "N1" and pd.isna(got.iloc[1])


def test_distances_are_the_same_in_every_direction():
    km = 0.001 * np.pi / 180 * 6371
    a, north, east = xy([-33, -33.001, -33], [151, 151, 151.001])
    assert np.linalg.norm(a - north) == pytest.approx(km, rel=1e-3)
    assert np.linalg.norm(a - east) == pytest.approx(km * np.cos(np.radians(33)), rel=1e-3)
