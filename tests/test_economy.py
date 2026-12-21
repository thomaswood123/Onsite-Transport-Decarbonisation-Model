import pandas as pd
import pytest

from onsite.economy.offroad import remainder, sector_of, spread
from onsite.pipeline import config
from onsite.sites.crosswalk import build
from onsite.sites.diesel import npi_diesel

SEC = config("national_controls")["sectors"]


def test_sector_codes():
    assert sector_of("0600", SEC) == "mining"
    assert sector_of("060", SEC) == "mining"
    assert sector_of("2921", SEC) == "utilities"
    assert sector_of("4710", SEC) is None


def test_named_sites_plus_spread_equals_statistics():
    master = pd.DataFrame({"state": ["TAS"], "anzsic": ["1111"], "diesel_ml": [2.0]})
    rem = remainder(master, {"TAS": {"manufacturing": 7}}, SEC)
    jobs = pd.DataFrame({"sa2_code": [1, 2], "sa2_name": ["a", "b"], "state": ["TAS"] * 2,
                         **{d: [1, 3] for d in "ABCDEFGHIJKLMNOPQRS"}})
    out = spread(rem, jobs, SEC)
    assert out.offroad_ml_manufacturing.sum() + 2 == pytest.approx(7)
    assert out.offroad_ml_manufacturing.tolist() == pytest.approx([1.25, 3.75])


def test_npi_diesel_needs_the_diesel_signature():
    n = pd.DataFrame({"npi_facility_id": [1, 2], "fugitive_nox_t": [200.0, 200.0],
                      "fugitive_pm25_t": [12.0, 0.1]})
    d = npi_diesel(n, {"low": 14, "central": 20, "high": 37}, [0.045, 0.11])
    assert d.npi_ml_central.iloc[0] == 10
    assert pd.isna(d.npi_ml_central.iloc[1])


def test_crosswalk_keeps_states_apart():
    s = pd.DataFrame({"site_id": ["x"], "facility": ["Acme Coal Mine"], "anzsic": ["060"],
                      "state": ["NSW"]})
    n = pd.DataFrame({"npi_facility_id": [7, 8], "facility_name": ["Acme", "Acme"],
                      "state": ["QLD", "NSW"], "anzsic": ["0600", "0600"]})
    x = build(s, n, {"mines": {}, "others": {}, "no_match": {}, "networks": {}})
    assert x.npi_facility_id.tolist() == [8]
