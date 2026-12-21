"""One best diesel estimate per site, combining the CER gas method and the NPI method.

NPI method: mobile diesel plant reports its nitrogen oxides (NOx) as a fugitive emission, so
fugitive NOx divided by a factor gives diesel. The factor is calibrated on mines where the CER
gas method already gives diesel. The PM2.5 to NOx ratio screens out other sources.
"""
from __future__ import annotations

import pandas as pd


def calibrate(sites: pd.DataFrame, npi: pd.DataFrame, cross: pd.DataFrame) -> pd.DataFrame:
    x = cross.merge(npi[["npi_facility_id", "fugitive_nox_t"]], on="npi_facility_id")
    x = x.groupby("site_id").fugitive_nox_t.sum().rename("nox_t")
    c = sites[sites.mine_type.eq("open_cut") & sites.confidence.isin(["high", "medium"])
              & sites.gas_tj.fillna(0).lt(100)].merge(x, on="site_id")
    c = c[c.nox_t.gt(0) & c.offroad_ml.gt(1)]
    return c.assign(nox_t_per_ml=c.nox_t / c.offroad_ml)[
        ["site_id", "facility", "state", "offroad_ml", "nox_t", "nox_t_per_ml"]]


def npi_diesel(npi: pd.DataFrame, factor: dict, band: list[float]) -> pd.DataFrame:
    d = npi.copy()
    ratio = d.fugitive_pm25_t / d.fugitive_nox_t
    has = d.fugitive_nox_t.gt(0)
    ok = has & ratio.between(*band)
    d["pm25_to_nox"] = ratio.where(has)
    d["npi_status"] = "no fugitive NOx reported"
    d.loc[has & ~ok, "npi_status"] = "NOx not diesel-like"
    d.loc[ok, "npi_status"] = "diesel signature"
    for name, f in (("central", factor["central"]), ("low", factor["high"]),
                    ("high", factor["low"])):
        d[f"npi_ml_{name}"] = (d.fugitive_nox_t / f).where(ok)
    return d


def combine(sites: pd.DataFrame, npi_d: pd.DataFrame, cross: pd.DataFrame,
            gas_margin: float, cap_ml: float) -> pd.DataFrame:
    """Master site list: every CER facility, then every NPI facility not already covered.

    A site outside the Safeguard Mechanism emits under 100,000 t CO2-e, so its diesel cannot
    exceed `cap_ml`.
    """
    x = cross.merge(npi_d, on="npi_facility_id", suffixes=("", "_npi"))
    ids = x.groupby("site_id").npi_facility_id.agg(lambda v: ";".join(map(str, v)))
    ml = x.groupby("site_id")[["npi_ml_central", "npi_ml_low", "npi_ml_high"]].sum(min_count=1)
    loc = x.groupby("site_id")[["latitude", "longitude", "postcode"]].first()
    # A record shared by several CER facilities cannot be split, so it is not used for diesel.
    shared = set(cross[cross.npi_facility_id.duplicated(keep=False)].site_id)
    s = sites.set_index("site_id").join(ids.rename("npi_facility_ids")).join(ml).join(loc)
    gas = s.offroad_ml.notna() & s.confidence.isin(["high", "medium"])
    use_npi = ~gas & s.npi_ml_central.gt(0) & ~s.index.isin(shared)
    s["diesel_ml"] = s.offroad_ml.where(gas).fillna(s.npi_ml_central.where(use_npi))
    s["diesel_ml_low"] = (s.offroad_ml * (1 - gas_margin)).where(gas).fillna(
        s.npi_ml_low.where(use_npi))
    s["diesel_ml_high"] = (s.offroad_ml * (1 + gas_margin)).where(gas).fillna(
        s.npi_ml_high.where(use_npi))
    s["diesel_method"] = "none"
    s.loc[gas, "diesel_method"] = "CER gases"
    s.loc[use_npi, "diesel_method"] = "NPI nitrogen oxides"
    s = s.reset_index().assign(source_list="Safeguard", capped=False)
    rest = npi_d[~npi_d.npi_facility_id.isin(cross.npi_facility_id)].copy()
    rest["site_id"] = "NPI-" + rest.npi_facility_id.astype(str)
    rest["npi_facility_ids"] = rest.npi_facility_id.astype(str)
    rest = rest.rename(columns={"facility_name": "facility",
                                "registered_business_name": "responsible_emitter"})
    has = rest.npi_ml_central.notna()
    for k in ("", "_low", "_high"):
        rest[f"diesel_ml{k}"] = rest["npi_ml_" + (k[1:] or "central")].clip(upper=cap_ml)
    rest["capped"] = rest.npi_ml_central.gt(cap_ml)
    rest["diesel_method"] = has.map({True: "NPI nitrogen oxides", False: "none"})
    rest["source_list"] = "NPI only"
    cols = ["site_id", "source_list", "facility", "responsible_emitter", "state", "postcode",
            "latitude", "longitude", "anzsic", "mine_type", "employees", "npi_facility_ids",
            "npi_status", "diesel_ml", "diesel_ml_low", "diesel_ml_high", "diesel_method",
            "capped", "road_rail_ml"]
    return pd.concat([s, rest], ignore_index=True).reindex(columns=cols)
