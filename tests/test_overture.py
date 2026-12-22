import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest
import shapely

from onsite.ingest import overture
from onsite.pipeline import config

RULES = config("overture")


def write(path, rows, old=False):
    """rows: id, name, hierarchy, confidence, status, country"""
    d = [{"id": i, "geometry": shapely.to_wkb(shapely.Point(151.0, -33.0)),
          "names": {"primary": n}, "brand": None, "phones": ["+61 2 5550 0000"],
          "addresses": [{"country": c}] if c else None, "confidence": f, "operating_status": s,
          "sources": [{"dataset": "meta"}],
          **({"categories": {"primary": h[-1]}} if old else
             {"taxonomy": {"primary": h[-1], "hierarchy": h}})}
         for i, n, h, f, s, c in rows]
    pq.write_table(pa.Table.from_pylist(d), path)
    return path


@pytest.mark.parametrize("old", [False, True])
def test_reads_both_file_layouts_and_drops_contacts(tmp_path, old):
    f = write(tmp_path / "a.parquet", [
        ("1", "Bob's Mill", ["services_and_business", "sawmill"], 0.9, "open", "AU"),
        ("2", "Port Moresby Cafe", ["food_and_drink", "cafe"], 0.9, "open", "PG"),
        ("3", "No Country Cafe", ["food_and_drink", "cafe"], 0.9, None, None)], old)
    p = overture.read(f)
    assert p.overture_id.tolist() == ["1", "3"]
    assert p.category.tolist() == ["sawmill", "cafe"]
    assert p.latitude[0] == -33 and p.source[0] == "meta"
    assert "phones" not in p


def test_a_file_that_is_not_places_is_refused(tmp_path):
    pq.write_table(pa.table({"id": ["1"], "geometry": [b""]}), tmp_path / "x.parquet")
    with pytest.raises(ValueError):
        overture.read(tmp_path / "x.parquet")
    (tmp_path / "none").mkdir()
    with pytest.raises(FileNotFoundError):
        overture.find(tmp_path / "none")


def test_closed_doubtful_and_unnamed_places_go():
    p = pd.DataFrame({"name": ["a", "b", "c", None, "e"], "status": [
        "open", "permanently_closed", None, "open", "temporarily_closed"],
        "confidence": pd.array([0.9, 0.9, 0.2, 0.9, None], dtype="Float64")})
    assert overture.usable(p, 0.5).name.tolist() == ["a"]


@pytest.mark.parametrize("path,name,division,rule", [
    ("services_and_business>b2b_service>manufacturer>glass_manufacturer", "X", "C", "category"),
    ("something>new>steel_fabricator", "X", "C", "words"),
    ("food_and_drink>non_alcoholic_beverage_venue>coffee_shop", "X", "H", "category"),
    ("food_and_drink>odd_new_label", "X", "H", "category"),
    ("cultural_and_historic>odd_new_label", "X", "R", "top"),
    ("brand_new_top", "X", "unknown", "nothing"),
    ("", "X", "unknown", "nothing"),
    # The name decides only where the category is vague or missing.
    ("", "Smith Joinery", "C", "name"),
    ("", "Mill Creek", "none", "name"),
    ("", "Creek Street Plumbing", "E", "name"),
    ("services_and_business>b2b_service>wholesaler", "ABC Welding", "C", "name"),
    ("services_and_business>b2b_service>wholesaler", "ABC Trading", "F", "category"),
    ("food_and_drink>casual_eatery>cafe", "The Joinery", "H", "category"),
])
def test_category_decides_then_name_if_vague(path, name, division, rule):
    r = overture.classify(pd.DataFrame({"path": [path], "name": [name]}), RULES).iloc[0]
    assert (r.division, r["rule"]) == (division, rule)


def test_rules_use_each_category_once_and_real_divisions():
    every = [c for cs in RULES["categories"].values() for c in cs]
    assert len(every) == len(set(every))
    used = {*RULES["categories"], *RULES["top"].values(), *(d for d, _ in RULES["words"]),
            *(d for d, _ in RULES["names"])}
    assert used <= {*"ABCDEFGHIJKLMNOPQRS", "none", "unknown"}


OSM = pd.DataFrame({"site_id": ["O1", "O2"], "name": ["Smith Steel", "Harbour Offices"],
                    "brand": None, "operator": None, "division": ["C", "unknown"], "tag": "t",
                    "latitude": [-33.0, -33.1], "longitude": [151.0, 151.0]})


def places(rows):
    return pd.DataFrame(rows, columns=["overture_id", "name", "latitude", "longitude", "division",
                                       "confidence"]).assign(brand=None, category="c",
                                                                             path="x", source="meta")


def test_match_by_name_and_distance_and_combine_without_doubles():
    p = places([("a", "SMITH STEEL", -33.001, 151.0, "C", .9),         # same name, 110 m
                ("b", "Smith Steel Pty Ltd", -33.0004, 151.0, "C", .9),  # similar, 45 m
                ("c", "Smith Steel", -33.05, 151.0, "C", .9),            # another branch
                ("d", "Jones Bakery", -33.0, 151.0, "G", .9),            # next door
                ("e", "Harbour Offices", -33.1, 151.0, "M", .9)])
    p["osm_match"] = overture.match(p, OSM, 0.3, 0.1)
    assert [x or "" for x in p.osm_match] == ["O1", "O1", "", "", "O2"]
    both = overture.combine(OSM, p).set_index("site_id")
    assert set(both.index) == {"O1", "O2", "OVT-c", "OVT-d"}
    assert both.division["O2"] == "M" and both.in_both["O1"] and not both.in_both["OVT-c"]


def test_repeats_keep_the_most_certain():
    p = places([("a", "X Co", -33.0, 151.0, "C", .6), ("b", "x co", -33.0, 151.0, "C", .9),
                ("c", "Smith Steel Sydney", -33.0, 151.0, "C", .7),
                ("d", "Smith Steel", -33.0003, 151.0, "C", .8),      # 33 m, similar name
                ("e", "Smith Steel Cafe", -33.0, 151.0, "H", .5)])   # another industry
    assert set(overture.repeats(p, 0.1).overture_id) == {"b", "d", "e"}


def test_home_businesses_away_from_others_are_not_listed():
    p = places([("a", "J Citizen Plumbing", -33.5, 151.0, "E", .9),
                ("b", "Main St Plumbing", -33.0, 151.0, "E", .9),
                ("c", "Corner Cafe", -33.7, 151.0, "H", .9),
                ("d", "Kay's Nails", -33.6, 151.0, "S", .9),
                ("e", "Old Cafe", -33.8, 151.0, "H", .3),
                ("f", "Next Door Plumbing", -33.8, 151.0, "E", .9)])
    p.loc[3, "path"] = "lifestyle_services>nail_salon"
    assert overture.likely_home(p, OSM, RULES, 0.1).tolist() == [True, False, False, True, False,
                                                                 True]


def balanced(rows, limit):
    p = pd.DataFrame(rows, columns=["site_id", "division", "sa2_code", "source", "confidence",
                                    "brand", "dataset"])
    return set(p.site_id[overture.balance(p, limit, RULES)])


def test_balance_keeps_the_best_up_to_the_official_count():
    limit = pd.DataFrame({"sa2_code": ["101010001", "102010001"], "division": "G",
                          "with_premises": [3, 1]})
    a, b, new = "101010001", "102010001", "Overture Maps"
    got = balanced([("osm", "G", a, "OpenStreetMap", None, None, None),
                    ("best", "G", a, new, .95, None, "meta"),
                    ("next", "G", a, new, .7, None, "meta"),
                    ("over", "G", a, new, .6, None, "meta"),
                    ("chain", "G", a, new, .95, "Bigco", "meta"),
                    ("weak chain", "G", a, new, .7, "Bigco", "meta"),
                    ("own list", "G", a, new, .79, "Bigco", "AllThePlaces"),
                    ("school", "P", a, new, .95, None, "meta"),
                    ("weak school", "P", a, new, .8, None, "meta")], limit)
    assert got == {"osm", "best", "next", "chain", "own list", "school"}
    # Room left over in the state goes to well-supported places only.
    got = balanced([("1", "G", b, new, .99, None, "meta"), ("2", "G", b, new, .95, None, "meta"),
                    ("3", "G", b, new, .8, None, "meta")], limit)
    assert got == {"1", "2"}
