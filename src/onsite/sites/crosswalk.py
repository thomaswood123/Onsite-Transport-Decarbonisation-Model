"""Match CER Safeguard facilities to National Pollutant Inventory (NPI) facilities."""
from __future__ import annotations

import re

import pandas as pd

GENERIC = {"mine", "mines", "coal", "operations", "operation", "project", "pty", "ltd", "limited", "complex", "open", "cut", "and", "the", "gold", "iron", "ore", "plant", "facility", "site", "minesite", "of", "colliery", "underground", "surface", "incl", "including"}
MINING_CODES = ("06", "08", "09", "21")


def tokens(name: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", str(name).lower())) - GENERIC


def build(sites: pd.DataFrame, npi: pd.DataFrame, overrides: dict) -> pd.DataFrame:
    manual = {**overrides["mines"], **overrides["others"]}
    known = set(npi.npi_facility_id)
    mines = npi[npi.anzsic.str[:2].isin(MINING_CODES)]
    rows = []
    for s in sites.itertuples():
        if s.facility in manual:
            ids = [i for i in manual[s.facility] if i in known]
            rows += [(s.site_id, s.facility, i, "checked by eye") for i in ids]
            continue
        if s.facility in overrides["networks"]:
            hit = npi.registered_business_name.fillna("").str.contains(
                overrides["networks"][s.facility], case=False, regex=True)
            rows += [(s.site_id, s.facility, i, "network, by operator name")
                     for i in npi[hit].npi_facility_id]
            continue
        if s.anzsic not in ("060", "080") or s.facility in overrides["no_match"]:
            continue
        t = tokens(s.facility)
        best, best_id = 0.0, None
        for c in mines[mines.state.eq(s.state)].itertuples():
            u = tokens(c.facility_name)
            score = len(t & u) / max(1, min(len(t), len(u)))
            if score > best:
                best, best_id = score, c.npi_facility_id
        if best >= 0.6:
            rows.append((s.site_id, s.facility, best_id, "name match, checked by eye"))
    return pd.DataFrame(rows, columns=["site_id", "facility", "npi_facility_id", "match"])
