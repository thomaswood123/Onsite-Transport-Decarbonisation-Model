"""Load the National Pollutant Inventory (NPI) and keep what the diesel method needs."""
from pathlib import Path

import pandas as pd

SUBSTANCES = {"Oxides of Nitrogen": "nox", "Carbon monoxide": "co",
              "Particulate Matter ≤2.5 µm (PM2.5)": "pm25"}


def load(folder: str | Path, year: str) -> pd.DataFrame:
    """One row per facility reporting in `year`, with fugitive and point emissions in tonnes."""
    folder = Path(folder)
    r = pd.read_csv(folder / "reports.csv", encoding="utf-8-sig", low_memory=False,
                    dtype={"primary_anzsic_class_code": str, "postcode": str})
    r = r[r.report_year.eq(year)]
    if r.facility_id.duplicated().any():
        raise ValueError("more than one report per facility")
    r = r.assign(anzsic=r.primary_anzsic_class_code.str.zfill(4))
    cols = ["report_year", "facility_id", "substance_name", "air_point_emission_kg",
            "air_fugitive_emission_kg"]
    parts = [c[c.report_year.eq(year) & c.substance_name.isin(SUBSTANCES)] for c in
             pd.read_csv(folder / "emissions.csv", usecols=cols, encoding="utf-8-sig",
                         chunksize=200_000, low_memory=False)]
    e = pd.concat(parts)
    e["s"] = e.substance_name.map(SUBSTANCES)
    p = e.pivot_table(index="facility_id", columns="s", aggfunc="sum",
                      values=["air_point_emission_kg", "air_fugitive_emission_kg"]) / 1000
    p.columns = [("point_" if "point" in a else "fugitive_") + b + "_t" for a, b in p.columns]
    keep = ["facility_id", "facility_name", "registered_business_name", "state", "suburb",
            "postcode", "latitude", "longitude", "anzsic", "primary_anzsic_class_name",
            "employees"]
    return r[keep].merge(p, left_on="facility_id", right_index=True, how="left") \
        .rename(columns={"facility_id": "npi_facility_id"})
