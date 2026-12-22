import pandas as pd
import pytest

from onsite.ingest.kiln import by_site
from onsite.reconcile.ceiling import check_sites

A = {"heat_efficiency": 0.8, "t_per_tj": {"natural gas": 50.0}}


def kiln_rows():
    k = pd.DataFrame({"npi_facility_id": ["1", "2"], "main_fuel": ["natural gas", None],
                      "heat_tj": [80.0, None], "grid_gwh": [1.0, 2.0],
                      "electricity_gwh": [1.0, 3.0], "generation_gwh": [0.0, 1.0],
                      "electricity_confidence": ["low", "low"], "kiln_sector": ["x", "x"]})
    master = pd.DataFrame({"site_id": ["a"], "npi_facility_ids": ["1;2"]})
    return by_site(master, k, A)


def test_kiln_adds_every_facility_at_a_site():
    r = kiln_rows().iloc[0]
    assert (r.kiln_facilities, r.electricity_gwh) == (2, 4.0)
    assert r.kiln_t == pytest.approx(80 / 0.8 * 50)  # a site with no heat adds nothing


@pytest.mark.parametrize("covered,over", [(8000, False), (7000, True)])
def test_ceiling_adds_vehicles_and_heat(covered, over):
    base = pd.DataFrame({"site_id": ["a"], "facility": ["A"], "covered_t": [covered],
                         "diesel_t_co2e": [0.0], "method": ["none"]})
    master = pd.DataFrame({"site_id": ["a"], "diesel_ml": [1.0]})
    r = check_sites(base, master, kiln_rows(), 2700, 0.02).iloc[0]
    assert r.onsite_t == 2700
    assert bool(r.over) is over
