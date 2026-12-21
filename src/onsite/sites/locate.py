"""Give each named site its SA2, so site results can be checked against area totals."""
from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import pandas as pd

STATES = dict(zip("123456789", ["NSW", "VIC", "QLD", "SA", "WA", "TAS", "NT", "ACT", "OT"]))


def state_of(sa2_code: pd.Series) -> pd.Series:
    return sa2_code.str[0].map(STATES)


def add_sa2(master: pd.DataFrame, boundaries: str | Path) -> pd.DataFrame:
    areas = gpd.read_file(boundaries)[["SA2_CODE21", "SA2_NAME21", "geometry"]]
    has = master.latitude.notna() & master.longitude.notna()
    pts = gpd.GeoDataFrame(master.loc[has, ["site_id"]], crs="EPSG:7844",
                           geometry=gpd.points_from_xy(master.longitude[has],
                                                       master.latitude[has]))
    hit = pts.sjoin(areas.to_crs(7844), predicate="within").drop_duplicates("site_id")
    out = master.merge(hit[["site_id", "SA2_CODE21", "SA2_NAME21"]], on="site_id", how="left")
    return out.rename(columns={"SA2_CODE21": "sa2_code", "SA2_NAME21": "sa2_name"})
