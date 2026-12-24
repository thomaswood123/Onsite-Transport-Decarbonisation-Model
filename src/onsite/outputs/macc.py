"""Dashboard tables for the abatement cost curve, site power facts and the vehicle counts found for each site."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from onsite.policy.macc import NAMES, PARTS

WORK = {"large_mine": "Haul trucks and support machines", "pit_haul": "Haul trucks", "mine_support": "Support machines",
        "ug_haul": "Underground trucks and loaders", "ug_crew": "Underground crew and service",
        "yard_handling": "Forklifts and yard machines", "trains": "Trains", "long_freight": "Road trains",
        "fixed": "Generators and pumps"}
SUPPLY = {"gas": "Gas station", "diesel": "Diesel station", "unknown": "Coal and gas plant", "nsw": "State grid", "qld": "State grid",
          "vic": "State grid", "sa": "State grid", "tas": "State grid", "nt": "Territory grid", "wa_south": "South west WA grid",
          "wa_north": "Pilbara grid"}
TOPICS = {
    "power_source": "Power supply", "grid_connection": "Grid connection", "electricity_use": "Electricity use",
    "max_demand": "Highest demand", "gas_generation": "Gas station", "diesel_generation": "Diesel station",
    "coal_mine_gas_generation": "Coal mine gas station", "solar": "Solar", "wind": "Wind", "battery": "Battery",
    "pumped_hydro": "Pumped hydro", "renewable_share": "Share from wind and solar", "power_contract": "Power contract",
    "gas_contract": "Gas contract", "diesel_contract": "Diesel supply", "power_price": "Power price", "material_moved": "Material moved",
    "ore_mined": "Ore mined", "strip_ratio": "Waste to ore", "haul_distance": "Haul distance", "pit_depth": "Pit depth",
    "ramp_grade": "Ramp grade", "autonomous_haulage": "Driverless trucks", "trolley": "Overhead lines",
    "conveyor_or_ipcc": "Conveyors", "truck_age_or_renewal": "Fleet renewal and mining contracts", "site_diesel": "Diesel use",
    "diesel_by_use": "What burns diesel", "diesel_price": "Diesel price", "abatement_project": "Emission project",
    "abatement_cost": "Stated cost", "project_capex": "Project cost", "electrification_study": "Electrification",
    "renewable_diesel": "Renewable diesel", "fuel_efficiency": "Fuel saving", "emissions_target": "Target",
    "site_emissions": "Emissions", "safeguard_position": "Safeguard position"}
LEAVE_OUT = "DO NOT USE"


def facts(e: pd.DataFrame, named: pd.Series) -> pd.DataFrame:
    """What sources say about each site's power, haulage and emission projects."""
    e = e[e.site_id.isin(named.index) & ~e.note.astype(str).str.contains(LEAVE_OUT)]
    order = {k: i for i, k in enumerate(TOPICS)}
    e = e.assign(at=e.topic.map(order)).sort_values(["site_id", "at"])
    number = pd.to_numeric(e.value, errors="coerce")
    shown = e.value.fillna("").astype(str).str.replace(r"\.0$", "", regex=True)
    shown = shown.where(~number.abs().ge(10000), number.map(lambda v: "" if np.isnan(v) else f"{v:,.0f}"))
    amount = (shown + " " + e.unit.fillna("")).str.strip()
    return pd.DataFrame({"site_id": e.site_id, "topic": e.topic.map(TOPICS), "amount": amount, "status": e.status, "year": e.year.astype(str)
                         .str.replace(r"\.0$", "", regex=True).replace("nan", None), "who": e.counterparty,
                         "detail": e.detail.astype(str).str.slice(0, 260).replace("nan", None), "source_name": e.source_name.astype(str).str.slice(0, 90),
                         "url": e.url})


def capacity(e: pd.DataFrame) -> pd.DataFrame:
    """Largest running figure for each technology at a site, MW. Farms shared by several sites repeat."""
    q = e[e.topic.isin(["solar", "wind", "battery", "gas_generation", "diesel_generation"]) & e.unit.astype(str).str.match(r"^MWp?$")]
    q = q.assign(value=pd.to_numeric(q.value, errors="coerce")).dropna(subset=["value"])
    live = q[q.status.eq("operating")].groupby(["site_id", "topic"]).value.max().unstack()
    soon = q[q.status.isin(["under_construction", "contracted", "approved"]) & q.topic.isin(["solar", "wind"])]
    live["coming"] = soon.groupby(["site_id", "topic"]).value.max().groupby("site_id").sum()
    return live


def power(known: pd.DataFrame, macc: pd.DataFrame, e: pd.DataFrame) -> pd.DataFrame:
    mw = capacity(e)
    p = macc.set_index("site_id")
    out = known.drop(columns=["price_region", "supply", "later"]).assign(supply=known.supply.map(SUPPLY))
    out = out.join(mw.reindex(columns=["solar", "wind", "battery", "gas_generation", "diesel_generation", "coming"]), on="site_id")
    out["price"], out["ef_now"], out["ef_2035"] = (out.site_id.map(p[c]) for c in ("price", "ef_2026", "ef_2035"))
    return out


def by_site(steps: pd.DataFrame, work: pd.DataFrame, year: int, at: list[float]) -> pd.DataFrame:
    """One row a site: tonnes that can be cut at or below each cost, and the average cost of all but the fuel step."""
    s = steps[steps.year.eq(year) & steps["view"].eq("economy")]
    every = pd.Index(work.site_id.unique(), name="site_id")          # sites shut by then keep a row, with no cut
    out = pd.DataFrame({f"kt_{int(k)}": s[s.step_per_t <= k].groupby("site_id").step_kt.sum() for k in at}).reindex(every)
    out["kt_all"] = s.groupby("site_id").step_kt.sum()
    m = s[s.option.ne("renewable_diesel")]
    t = m.groupby("site_id")[["step_kt", "step_cost_m", "capital_m"]].sum()
    out["machines_kt"], out["per_t"] = t.step_kt, t.step_cost_m / t.step_kt * 1000
    last = m.sort_values("step").groupby(["site_id", "move"]).tail(1).groupby("site_id")
    out["capital_m"] = last.capital_m.sum()
    big = m.sort_values("step_kt").groupby("site_id").tail(1).set_index("site_id")
    out["main"], out["main_per_t"] = big.option.map(NAMES), big.step_per_t
    out["ml"] = work.groupby("site_id")[["ml", "support_ml"]].sum().sum(axis=1)
    out["left"] = (work.groupby("site_id").last_year.max() - year + 1).clip(lower=0)
    return out.fillna({f"kt_{int(k)}": 0.0 for k in at} | {"kt_all": 0.0, "machines_kt": 0.0, "capital_m": 0.0}).reset_index()


def trucks_found(ev: pd.DataFrame, fleet: pd.DataFrame, model: pd.Series) -> pd.DataFrame:
    """Haul trucks at each large mine with a source: the count, and what the rule alone would give."""
    e = ev[ev.type.eq("haul_trucks") & ev.basis.ne("company_table")].drop_duplicates("facility").set_index("facility")
    f = fleet[fleet.type.eq("haul_trucks") & fleet.facility.isin(e.index)]
    kind = {"whole_fleet": "Whole fleet", "planned_fleet": "Planning document", "derived": "Worked out", "at_least": "Minimum"}
    return pd.DataFrame({"site_id": f.site_id, "facility": f.facility, "found": f.facility.map(e["count"]), "basis": f.facility.map(e.basis).map(kind),
                         "date": f.facility.map(e.date), "used": f.central, "rule": f.site_id.map(model).round(), "note": f.facility.map(e.note),
                         "url": f.facility.map(e.source)}).sort_values("used", ascending=False)


def tables(root: Path, paths: dict, cfg: dict, reg: dict, cal: pd.DataFrame, share: pd.Series, clean) -> tuple[dict, dict]:
    proc, evid = root / paths["processed_dir"], paths["evidence"]
    steps, every = pd.read_csv(proc / "macc_steps.csv"), pd.read_csv(proc / "macc_options.csv")
    work, macc = pd.read_csv(proc / "macc_work.csv"), pd.read_csv(proc / "macc_power.csv")
    tests = pd.read_csv(proc / "macc_tests.csv")
    e = pd.read_csv(root / evid["site_energy"])
    known, year = pd.read_csv(root / evid["site_power"]), cfg["main_year"]
    master = pd.read_csv(proc / "site_master_2024-25.csv").drop_duplicates("site_id").set_index("site_id")
    names = master.facility.str.replace(r"^[A-Z]{3}\d\d ", "", regex=True)
    sites = by_site(steps, work, year, cfg["at"])
    sites = sites[sites.ml.ge(cfg["show_ml"])].sort_values(["kt_all", "ml"], ascending=False)
    sites.insert(1, "asset", sites.site_id.map(names))
    p = macc.set_index("site_id")
    sites["supply"], sites["ef"], sites["price"] = sites.site_id.map(p.supply).map(SUPPLY), sites.site_id.map(p[f"ef_{year}"]), sites.site_id.map(p.price)
    sites["found"] = sites.site_id.map(p.found)
    ids = {k: i for i, k in enumerate(sites.site_id)}
    keep = steps[steps.site_id.isin(ids) & steps.step_kt.gt(0.05)]
    curve = pd.DataFrame({"site": keep.site_id.map(ids), "move": keep.move, "option": keep.option, "year": keep.year, "view": keep["view"],
                          "kt": keep.step_kt.round(2), "per_t": keep.step_per_t.round(0), "cost_m": keep.step_cost_m.round(2),
                          "capital_m": keep.capital_m.round(1), "ml": keep.ml.round(2), "gwh": keep.gwh.round(1)})
    o = every[every.site_id.isin(ids) & every.year.eq(year) & every["view"].eq("economy")]
    o = o[o.site_id.isin(sites.site_id[sites.ml.ge(cfg["show_options_ml"])])]
    opts = pd.DataFrame({"site": o.site_id.map(ids), "move": o.move, "option": o.option, "per_t": o.per_t.round(0), "net_kt": o.net_kt.round(2),
                         "tail_kt": o.tail_kt.round(2), "years": o.years, **{k: (-o[k]).round(1) for k in PARTS}})
    every_step = steps[steps.year.eq(year) & steps["view"].eq("economy")]
    fleet, ev = pd.read_csv(proc / "site_fleet_2024-25.csv"), pd.read_csv(root / evid["fleet"])
    base = pd.read_csv(proc / "site_baseline_2024-25.csv").set_index("site_id").offroad_ml
    rule = base * (1 - share.reindex(base.index).fillna(0)) / (cal.ml.sum() / cal["count"].sum())
    found = trucks_found(ev, fleet, rule)
    pw = power(known, macc, e)
    ve = reg["value_of_emissions"]
    names_ = [{"kind": "option", "key": k, "name": v} for k, v in NAMES.items()] + [{"kind": "move", "key": k, "name": v} for k, v in WORK.items()]
    h = fleet[fleet.type.eq("haul_trucks")]
    level = h.evidence_level.str
    whole = every[every.year.eq(year) & every["view"].eq("economy") & every.option.eq("convert")]
    fuel = every_step[every_step.option.eq("renewable_diesel")]
    done = every_step[every_step.option.ne("renewable_diesel")]
    rio = ev[ev.facility.eq("Rio Tinto Pilbara, all mines")].set_index("type")["count"]
    first = {
        "k_year": year, "k_all_mt": every_step.step_kt.sum() / 1000, "k_sites": int(every_step.site_id.nunique()),
        **{f"k_upto_{int(q)}": every_step.step_kt[every_step.step_per_t <= q].sum() / 1000 for q in cfg["at"]},
        "k_fuel_mt": fuel.step_kt.sum() / 1000, "k_fuel_per_t": float(fuel.step_per_t.median()), "k_machines_mt": done.step_kt.sum() / 1000,
        "k_machines_per_t": done.step_cost_m.sum() / done.step_kt.sum() * 1000,
        "k_power_loss": 1 - whole.net_kt.sum() / whole.tail_kt.sum(), "k_converts": len(whole),
        "k_upto_value": every_step.step_kt[every_step.step_per_t <= ve[year]].sum() / 1000,
        "k_value_2035": ve[2035], "k_owner_0": steps.step_kt[steps.year.eq(year) & steps["view"].eq("owner") & steps.step_per_t.le(0)].sum() / 1000,
        "k_owner_cap": steps.step_kt[steps.year.eq(year) & steps["view"].eq("owner") & steps.step_per_t.le(reg["carbon_price"]["cap"])].sum() / 1000,
        "k_diesel_low_200": float(tests.set_index("test").upto_200["diesel_low"]) / 1000, "k_central_200": float(tests.set_index("test").upto_200["central"]) / 1000,
        "e_facts": len(e), "e_sites": int(e.site_id.nunique()), "e_power_sites": len(known), "e_contracts": int(known.contract.notna().sum()),
        "e_wind_solar_sites": int((pw[["solar", "wind"]].fillna(0).sum(axis=1) > 0).sum()),
        "f_mines": len(h), "f_counts": int((level.startswith("A") | level.startswith("B")).sum()), "f_floors": int(h.evidence_level.str.contains("minimum").sum()),
        "f_rule": cal.ml.sum() / cal["count"].sum(), "f_rule_low": cal.ml_per_truck.min(), "f_rule_high": cal.ml_per_truck.max(), "f_rule_mines": len(cal),
        "f_rio_trucks": float(rio["haul_trucks"])}
    return {"macc_curve": clean(curve), "macc_sites": clean(sites), "macc_options": clean(opts), "macc_power": clean(pw),
            "macc_tests": clean(tests), "macc_names": names_, "site_facts": clean(facts(e, sites.set_index("site_id").asset)),
            "trucks_found": clean(found)}, {k: (float(v) if isinstance(v, (float, np.floating)) else int(v)) for k, v in first.items()}
