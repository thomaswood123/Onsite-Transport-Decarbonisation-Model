"""Load the KILN site register: heat and electricity by pollutant inventory facility."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

COLUMNS = {
    "Site ID": "npi_facility_id", "Sector": "kiln_sector", "Main fuel": "main_fuel",
    "Heat demand (TJ/yr)": "heat_tj", "Grid electricity (GWh/yr)": "grid_gwh",
    "Total electricity use incl. on-site (GWh/yr)": "electricity_gwh",
    "On-site generation (GWh/yr)": "generation_gwh",
    "Electricity confidence": "electricity_confidence",
}


def load(path: str | Path) -> pd.DataFrame:
    k = pd.read_excel(path, sheet_name="Sites")
    k = k[list(COLUMNS)].rename(columns=COLUMNS)
    return k.assign(npi_facility_id=k.npi_facility_id.astype(str))


def by_site(master: pd.DataFrame, kiln: pd.DataFrame, a: dict) -> pd.DataFrame:
    """KILN totals for each model site. One site can hold several inventory facilities."""
    ids = master.npi_facility_ids.str.split(";")
    j = master.assign(npi_facility_id=ids)[["site_id", "npi_facility_id"]] \
        .explode("npi_facility_id").merge(kiln, on="npi_facility_id")
    factor = j.main_fuel.map(a["t_per_tj"])
    j["kiln_t"] = (j.heat_tj / a["heat_efficiency"] * factor).fillna(0)
    return j.groupby("site_id").agg(
        kiln_facilities=("npi_facility_id", "size"), kiln_sector=("kiln_sector", "first"),
        main_fuel=("main_fuel", "first"), heat_tj=("heat_tj", "sum"), kiln_t=("kiln_t", "sum"),
        grid_gwh=("grid_gwh", "sum"), electricity_gwh=("electricity_gwh", "sum"),
        generation_gwh=("generation_gwh", "sum"),
        electricity_confidence=("electricity_confidence", "first")).reset_index()
