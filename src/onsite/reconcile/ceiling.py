"""First test of the shared rule: vehicle diesel plus KILN heat must not exceed a site's
reported emissions."""
from __future__ import annotations

import pandas as pd


def check_sites(base: pd.DataFrame, master: pd.DataFrame, kiln: pd.DataFrame, t_per_ml: float,
               margin: float) -> pd.DataFrame:
    """One row per Safeguard site in KILN. `independent` is False where diesel was itself worked
    out from the site's reported gases, because those sites close by design."""
    d = base[["site_id", "facility", "covered_t", "diesel_t_co2e", "method"]] \
        .merge(master[["site_id", "diesel_ml"]], on="site_id").merge(kiln, on="site_id")
    d["onsite_t"] = d.diesel_t_co2e.where(d.diesel_t_co2e > 0, d.diesel_ml.fillna(0) * t_per_ml)
    d["used"] = (d.onsite_t + d.kiln_t) / d.covered_t
    d["independent"] = ~d.method.eq("three_gas")
    d["over"] = d.used > 1 + margin
    return d
