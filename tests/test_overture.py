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


@pytest.mark.parametrize("path,division,rule", [
    ("services_and_business>business_manufacturing_and_supply>cement_supplier", "C", "category"),
    ("services_and_business>something_new>steel_fabricator", "C", "words"),
    ("shopping>odd_new_label", "G", "top"),
    ("shopping>furniture_store", "G", "words"),
    ("automotive>automotive_repair", "S", "category"),
    ("geographic_entities>lake", "none", "category"),
    ("brand_new_top", "unknown", "nothing"),
    ("", "unknown", "nothing"),
])
def test_most_specific_category_decides(path, division, rule):
    r = overture.classify(pd.DataFrame({"path": [path]}), RULES).iloc[0]
    assert (r.division, r["rule"]) == (division, rule)


def test_rules_use_each_category_once_and_real_divisions():
    every = [c for cs in RULES["categories"].values() for c in cs]
    assert len(every) == len(set(every))
    used = {*RULES["categories"], *RULES["top"].values(), *(d for d, _ in RULES["words"])}
    assert used <= {*"ABCDEFGHIJKLMNOPQRS", "none", "unknown"}


OSM = pd.DataFrame({"site_id": ["O1", "O2"], "name": ["Smith Steel", "Harbour Offices"],
                    "brand": None, "operator": None, "division": ["C", "unknown"], "tag": "t",
                    "latitude": [-33.0, -33.1], "longitude": [151.0, 151.0]})


def places(rows):
    return pd.DataFrame(rows, columns=["overture_id", "name", "latitude", "longitude", "division",
                                       "confidence"]).assign(brand=None, category="c")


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
    p = places([("a", "X Co", -33.0, 151.0, "C", .6), ("b", "x co", -33.0, 151.0, "C", .9)])
    assert overture.repeats(p, 0.1).overture_id.tolist() == ["b"]


def test_trades_away_from_other_businesses_are_not_listed():
    p = places([("a", "J Citizen Plumbing", -33.5, 151.0, "E", .9),
                ("b", "Main St Plumbing", -33.0, 151.0, "E", .9),
                ("c", "Corner Cafe", -33.7, 151.0, "H", .9)])
    assert overture.likely_home(p, OSM, ["E", "I", "M", "N"], 0.1).tolist() == [True, False, False]
