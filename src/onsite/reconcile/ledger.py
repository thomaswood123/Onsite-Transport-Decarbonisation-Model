"""The shared site table: one row per site, year, policy run, kind of work and energy source. This is
the only thing SERVO and KILN read (METHOD section 7)."""
from __future__ import annotations

import numpy as np
import pandas as pd

GJ_PER_ML = 38_600          # diesel, as OT-002
FIELDS = ["site_id", "npi_facility_id", "sa2_code_2021", "calendar_year", "scenario", "source_model",
          "activity", "energy_carrier", "energy_tj", "peak_mw", "emissions_t", "low", "high",
          "emission_scope", "overlap_group", "confidence"]


def rows(paths: pd.DataFrame, master: pd.DataFrame, load_factor: float, kg_tj: float = 120.0,
         tonnes_per_kl: float = 2.71) -> pd.DataFrame:
    """paths: site_id, year, run, move, fossil_ml, renewable_ml, power_gwh, hydrogen_kt, emissions_t,
    low_t, high_t. Rows with no energy are left out."""
    m = master.set_index("site_id")
    parts = []
    for carrier, col, tj in (("diesel", "fossil_ml", GJ_PER_ML / 1000),
                             ("renewable_diesel", "renewable_ml", GJ_PER_ML / 1000),
                             ("electricity", "power_gwh", 3.6), ("hydrogen", "hydrogen_kt", kg_tj)):
        p = paths[paths[col].gt(1e-6)]
        fossil = carrier == "diesel"
        parts.append(pd.DataFrame({
            "site_id": p.site_id, "calendar_year": p.year, "scenario": p.run, "activity": p.move,
            "energy_carrier": carrier, "energy_tj": p[col] * tj,
            "peak_mw": p[col] * 1000 / 8760 / load_factor if carrier == "electricity" else np.nan,
            "emissions_t": p.emissions_t if fossil else 0.0,
            "low": p.low_t if fossil else np.nan, "high": p.high_t if fossil else np.nan}))
    out = pd.concat(parts, ignore_index=True)
    out["npi_facility_id"] = out.site_id.map(m.npi_facility_ids)
    out["sa2_code_2021"] = out.site_id.map(m.sa2_code)
    out["source_model"] = "onsite"
    out["emission_scope"] = np.where(out.energy_carrier.eq("electricity"), "site scope 2",
                                     "site scope 1")
    out["overlap_group"] = np.where(out.activity.eq("long_freight"), "road_freight_servo", "")
    out["confidence"] = np.where(out.activity.eq("large_haul"), "medium", "low")
    return out[FIELDS].sort_values(FIELDS[:1] + ["calendar_year", "scenario", "activity"],
                                   ignore_index=True)


def problems(t: pd.DataFrame, limit: pd.DataFrame) -> pd.DataFrame:
    """Sites above their limit in any year. limit: site_id, calendar_year, limit_t, which is today's
    vehicle emissions adjusted for growth in the site's own work."""
    e = t.groupby(["site_id", "scenario", "calendar_year"], as_index=False).emissions_t.sum() \
        .merge(limit, on=["site_id", "calendar_year"], how="left")
    return e[~(e.emissions_t <= e.limit_t * 1.001 + 1)]
