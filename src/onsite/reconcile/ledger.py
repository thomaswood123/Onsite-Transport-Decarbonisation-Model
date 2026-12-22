"""The shared site table: one row per site, year, policy run, kind of work and energy source. This is
the only thing SERVO and KILN read (METHOD section 7). KILN's rows are added from its site register, held
at today's level while the site is open, until KILN gives a yearly path. SERVO has no site rows: its
electric share of long trips is already inside the road freight rows."""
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


def kiln_rows(kiln: pd.DataFrame, master: pd.DataFrame, open_: pd.DataFrame, a: dict, load_factor: float,
              years: list[int], start: int) -> pd.DataFrame:
    """Heat and electricity from KILN's register for each site here. kiln: from ingest.kiln.by_site.
    open_: chance each closing site is still open, by year."""
    m = master.set_index("site_id")
    parts = []
    for y in years:
        still = kiln.site_id.map(open_.iloc[:, y - start]).fillna(1.0).to_numpy()
        base = {"site_id": kiln.site_id, "calendar_year": y, "scenario": "current", "low": np.nan, "high": np.nan}
        parts.append(pd.DataFrame(base | {
            "activity": "process_heat", "energy_carrier": kiln.main_fuel.fillna("not stated"),
            "energy_tj": kiln.heat_tj.fillna(0) / a["heat_efficiency"] * still, "peak_mw": np.nan,
            "emissions_t": kiln.kiln_t * still, "emission_scope": "site scope 1"}))
        gwh = kiln.electricity_gwh.fillna(0) * still
        parts.append(pd.DataFrame(base | {
            "activity": "site_electricity", "energy_carrier": "electricity", "energy_tj": gwh * 3.6,
            "peak_mw": gwh * 1000 / 8760 / load_factor, "emissions_t": 0.0,
            "emission_scope": "site scope 2"}))
    t = pd.concat(parts, ignore_index=True)
    t = t[t.energy_tj.gt(1e-6)].copy()
    t["npi_facility_id"], t["sa2_code_2021"] = t.site_id.map(m.npi_facility_ids), t.site_id.map(m.sa2_code)
    t["source_model"], t["overlap_group"], t["confidence"] = "kiln", "", "low"
    return t[FIELDS].reset_index(drop=True)


def limit_test(t: pd.DataFrame, base: pd.DataFrame, open_: pd.DataFrame, fair: set, start: int,
               margin: float) -> pd.DataFrame:
    """Vehicles plus heat against each site's reported emissions, by year on current settings. The limit
    falls with the chance that the site has shut. fair: sites where diesel was not worked out from the
    same emissions."""
    e = t[t.scenario.eq("current") & t.emission_scope.eq("site scope 1")]
    e = e.pivot_table(index=["site_id", "calendar_year"], columns="source_model", values="emissions_t",
                      aggfunc="sum", fill_value=0.0).reset_index()
    e = e[e.site_id.isin(base.site_id)]
    still = [open_.iloc[:, y - start].get(s, 1.0) for s, y in zip(e.site_id, e.calendar_year)]
    e["limit_t"] = e.site_id.map(base.set_index("site_id").covered_t).to_numpy() * np.array(still)
    e["used"] = (e.onsite + e.kiln) / e.limit_t.where(e.limit_t.gt(0))
    e["fair"] = e.site_id.isin(fair)
    e["over"] = e.used > 1 + margin
    return e


def power_test(t: pd.DataFrame) -> pd.DataFrame:
    """New vehicle charging against the power each site uses today, by run and year. KILN's rows are for
    current settings and stand for every run."""
    p = t[t.energy_carrier.eq("electricity")]
    now = p[p.source_model.eq("kiln")].set_index(["site_id", "calendar_year"]).energy_tj / 3.6
    v = p[p.source_model.eq("onsite")].groupby(["site_id", "calendar_year", "scenario"], as_index=False) \
        .agg(charging_gwh=("energy_tj", "sum"), charging_mw=("peak_mw", "sum"))
    v["charging_gwh"] /= 3.6
    first = now.groupby("site_id").max()
    v["today_gwh"] = v.site_id.map(first)
    v["times"] = v.charging_gwh / v.today_gwh.where(v.today_gwh.gt(0))
    return v
