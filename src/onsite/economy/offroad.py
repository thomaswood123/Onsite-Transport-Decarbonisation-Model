"""Off-road diesel by SA2 and sector.

For each state and sector: national statistics less diesel at named sites leaves a remainder,
which is spread across SA2s by jobs. Named sites are never spread.
"""
from __future__ import annotations

import pandas as pd


def sector_of(anzsic: str, sectors: dict) -> str | None:
    """CER codes are three-digit ANZSIC subdivisions or groups; NPI codes are four-digit classes."""
    if not isinstance(anzsic, str) or not anzsic.isdigit():
        return None
    two = int(anzsic[:2])
    if 46 <= two <= 53:
        return None  # transport: covered by the road and rail layers
    for name, s in sectors.items():
        if s["anzsic2"][0] <= two <= s["anzsic2"][1]:
            return name
    return None


def remainder(master: pd.DataFrame, controls: dict, sectors: dict) -> pd.DataFrame:
    # Energy statistics report the ACT within NSW.
    m = master.assign(sector=[sector_of(a, sectors) for a in master.anzsic],
                      state=master.state.replace({"ACT": "NSW"}))
    named = m.groupby(["state", "sector"]).diesel_ml.sum()
    rows = [(st, sec, ml, float(named.get((st, sec), 0.0)))
            for st, v in controls.items() for sec, ml in v.items()]
    r = pd.DataFrame(rows, columns=["state", "sector", "statistics_ml", "named_sites_ml"])
    r["remainder_ml"] = (r.statistics_ml - r.named_sites_ml).clip(lower=0)
    r["over_ml"] = (r.named_sites_ml - r.statistics_ml).clip(lower=0)
    return r


def spread(rem: pd.DataFrame, jobs: pd.DataFrame, sectors: dict) -> pd.DataFrame:
    """jobs: one row per SA2 with sa2_code, state and a column of jobs per ANZSIC division."""
    j = jobs.copy()
    j["state"] = j.state.replace({"ACT": "NSW"})
    out = jobs[["sa2_code", "sa2_name", "state"]].copy()
    for name, s in sectors.items():
        w = j[s["divisions"]].sum(axis=1)
        share = w / w.groupby(j.state).transform("sum")
        ml = rem[rem.sector.eq(name)].set_index("state").remainder_ml
        out[f"offroad_ml_{name}"] = (share * j.state.map(ml)).fillna(0)
    return out


def road_own_account(jobs: pd.DataFrame, pj: dict, sectors: dict) -> pd.DataFrame:
    """Road fuel (PJ) bought by non-transport industries, spread nationally by jobs."""
    out = jobs[["sa2_code"]].copy()
    for fuel, by_sector in pj.items():
        for name, v in by_sector.items():
            w = jobs[sectors[name]["divisions"]].sum(axis=1)
            out[f"road_{fuel}_pj_{name}"] = w / w.sum() * (v["abs"] - v["aes"])
    return out
