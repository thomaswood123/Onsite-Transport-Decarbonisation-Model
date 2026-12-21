"""Load the Clean Energy Regulator facility table extract."""
from pathlib import Path

import pandas as pd

NUMERIC = ["baseline_t", "covered_t", "co2_t", "ch4_t", "n2o_t"]


def load(path: str | Path) -> pd.DataFrame:
    df = pd.read_csv(path, dtype={"anzsic": str})
    for c in NUMERIC:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    if df.site_id.duplicated().any():
        raise ValueError("site_id must be unique")
    return df
