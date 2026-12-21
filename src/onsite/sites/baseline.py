"""First-pass baseline: diesel by site, then an indicative fleet count for open-cut mines."""
from __future__ import annotations

import pandas as pd

from onsite.energy.fingerprint import GAS, HEAVY, LIGHT, OFFROAD, offroad_from_n2o, solve_fuels

TRANSPORT_ANZSIC = {"461", "471", "472"}


def estimate(row: pd.Series, a: dict, underground: set[str]) -> dict:
    fac, gj = a["emission_factors"], a["diesel_gj_per_kl"]
    is_ug = row.facility in underground
    out = {"mine_type": "", "offroad_ml": None, "road_rail_ml": None, "gas_tj": None,
               "method": "none", "confidence": "none", "fit_error": None}
    if row.anzsic in ("060", "080"):
        out["mine_type"] = "underground_or_mixed" if is_ug else "open_cut"
    if row.anzsic == "060":
        out["offroad_ml"] = offroad_from_n2o(row.co2_t, row.n2o_t, fac) / gj
        out["method"] = "n2o_only"
        out["confidence"] = "low" if is_ug else "medium"
        return out
    if row.anzsic == "080" or row.anzsic in TRANSPORT_ANZSIC:
        fuels, err, grade = solve_fuels(row.co2_t, row.ch4_t, row.n2o_t, fac)
        out["fit_error"] = round(err, 4)
        if grade != "no_fit":
            n_fuels = sum(v > 0 for v in fuels.values())
            out.update(offroad_ml=fuels.get(OFFROAD, 0) / gj,
                       road_rail_ml=(fuels.get(HEAVY, 0) + fuels.get(LIGHT, 0)) / gj,
                       gas_tj=fuels.get(GAS, 0), method="three_gas",
                       # Three fuels on three gases always fits, so it is weaker evidence.
                       confidence="high" if grade == "good" and n_fuels < 3 else "medium")
    return out


def build(df: pd.DataFrame, a: dict, underground: set[str]) -> pd.DataFrame:
    est = pd.DataFrame([estimate(r, a, underground) for r in df.itertuples()], index=df.index)
    df = pd.concat([df, est], axis=1)
    for c in ("offroad_ml", "road_rail_ml", "gas_tj"):
        df[c] = pd.to_numeric(df[c])
    ml = df.offroad_ml.fillna(0) + df.road_rail_ml.fillna(0)
    ef = a["emission_factors"][OFFROAD]
    df["diesel_t_co2e"] = ml * a["diesel_gj_per_kl"] * sum(ef.values())
    df["diesel_share_of_covered"] = df.diesel_t_co2e / df.covered_t
    # Indicative haul trucks (about 220 t class equivalents), open-cut mines only.
    ok = df.mine_type.eq("open_cut") & df.confidence.isin(["high", "medium"])
    lpt = a["site_diesel_ml_per_haul_truck"]
    df["haul_trucks_central"] = (df.offroad_ml / lpt["central"]).where(ok).round()
    df["haul_trucks_low"] = (df.offroad_ml / lpt["high"]).where(ok).round()
    df["haul_trucks_high"] = (df.offroad_ml / lpt["low"]).where(ok).round()
    for k, v in a["units_per_haul_truck"].items():
        df[f"{k}_central"] = (df.haul_trucks_central * v).round()
    return df
