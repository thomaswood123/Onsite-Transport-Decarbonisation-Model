"""Fleet by site: use evidence where it exists, otherwise a rule calibrated on whole fleets."""
from __future__ import annotations

import pandas as pd

SUPPORT = ["dozers", "excavators", "graders", "wheel_loaders", "water_carts", "drills",
           "service_trucks"]


def calibrate(evidence: pd.DataFrame, diesel_ml: pd.Series) -> dict:
    """ML of off-road site diesel per haul truck, pooled across sites with whole fleets."""
    c = evidence[evidence.type.eq("haul_trucks") & evidence.calibrate.eq(1)].copy()
    c["ml"] = c.facility.map(diesel_ml)
    c["ml_per_truck"] = c.ml / c["count"]
    total_ml, total_n = c.ml.sum(), c["count"].sum()
    c["loo_count"] = c.ml * (total_n - c["count"]) / (total_ml - c.ml)
    c["loo_error"] = c.loo_count / c["count"] - 1
    return {"central": total_ml / total_n, "low": c.ml_per_truck.min(),
                "high": c.ml_per_truck.max(), "sites": c}


def support_ratios(evidence: pd.DataFrame, trucks_at_count: dict[str, dict[str, int]]) -> dict[str, dict]:
    """Support machines per haul truck, for coal and for metal mines. trucks_at_count: for each group, the
    trucks on the date a mine's support machines were counted. A type never counted in a group takes the
    ratio of all mines together."""
    def ratio(names: dict, t: str) -> float | None:
        e = evidence[evidence.type.eq(t) & evidence.facility.isin(names) & evidence.basis.ne("at_least")]
        return e["count"].sum() / sum(names[f] for f in e.facility) if len(e) else None
    every = {k: v for g in trucks_at_count.values() for k, v in g.items()}
    whole = {t: ratio(every, t) for t in SUPPORT}
    return {g: {t: whole[t] if (r := ratio(names, t)) is None else r for t in SUPPORT}
            for g, names in trucks_at_count.items()}


def haul_trucks(site: pd.Series, ev: pd.DataFrame, cal: dict, margin: dict) -> dict:
    """Low, central and high trucks with the evidence level used."""
    model = {k: site.offroad_ml / cal[c]
             for k, c in (("low", "high"), ("central", "central"), ("high", "low"))}
    rows = ev[ev.facility.eq(site.facility) & ev.type.eq("haul_trucks")]
    if rows.empty:
        return {**model, "level": "D modelled"}
    r = rows.iloc[0]
    n = r["count"]
    if r.basis == "at_least":
        return {"low": max(n, model["low"]), "central": max(n, model["central"]),
                    "high": max(n, model["high"]), "level": "D modelled, stated minimum"}
    m = margin[r.basis]
    label = {"whole_fleet": "A stated", "planned_fleet": "B planning document",
             "derived": f"{r.level} derived"}[r.basis]
    return {"low": n * (1 - m), "central": n, "high": n * (1 + m), "level": label}


def build(sites: pd.DataFrame, evidence: pd.DataFrame, a: dict, fixed: pd.Series | None = None):
    """Return (long fleet table, calibration). fixed: share of a site's diesel burnt in generators, by site_id."""
    sites = sites.copy()
    if fixed is not None:
        sites["offroad_ml"] *= 1 - sites.site_id.map(fixed).fillna(0.0)
    diesel = sites.set_index("facility").offroad_ml
    diesel = diesel[~diesel.index.duplicated()]
    cal = calibrate(evidence, diesel)
    ratios = support_ratios(evidence, a["trucks_at_support_count"])
    spread = a["support_ratio_spread"]
    use = sites[sites.mine_type.eq("open_cut") & sites.confidence.isin(["high", "medium"])]
    rows = []
    # A mine sold during the year is listed twice. Its count is split by diesel use.
    part = use.offroad_ml / use.groupby("facility").offroad_ml.transform("sum")
    for i, s in use.iterrows():
        kind = ratios["coal" if str(s.anzsic).startswith("06") else "metal"]
        ev = evidence.assign(count=evidence["count"] * part[i])
        t = haul_trucks(s, ev, cal, a["count_margin"])
        rows.append((s.site_id, s.facility, "haul_trucks", t["low"], t["central"], t["high"],
                     t["level"]))
        for k in SUPPORT:
            e = ev[ev.facility.eq(s.facility) & ev.type.eq(k)]
            if len(e):
                n, m = e.iloc[0]["count"], a["count_margin"][e.iloc[0].basis]
                rows.append((s.site_id, s.facility, k, n * (1 - m), n, n * (1 + m),
                             "A stated" if e.iloc[0].level == "A" else "B planning document"))
            else:
                rows.append((s.site_id, s.facility, k, t["low"] * kind[k] * (1 - spread),
                             t["central"] * kind[k], t["high"] * kind[k] * (1 + spread),
                             "D modelled"))
    fleet = pd.DataFrame(rows, columns=["site_id", "facility", "type", "low", "central", "high",
                                        "evidence_level"])
    fleet[["low", "central", "high"]] = fleet[["low", "central", "high"]].round()
    return fleet, {**cal, "ratios": ratios}
