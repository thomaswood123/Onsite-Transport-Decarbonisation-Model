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
WAYS = {"convert": "Convert the whole mine", "trolley": "Overhead lines on the ramps", "grid": "Power for generators and pumps",
        "renewable_diesel": "Renewable diesel", "hybrid_large_mine": "Hybrid haul trucks at large mines", "hybrid_pit_haul": "Hybrid trucks in small pits",
        "hybrid_mine_support": "Hybrid support machines", "hybrid_underground": "Hybrid machines underground", "hybrid_trains": "Hybrid trains",
        "hybrid_long_freight": "Hybrid road trains", "battery_pit_haul": "Battery trucks in small pits", "battery_mine_support": "Battery support machines in small pits",
        "battery_underground": "Battery machines underground", "battery_trains": "Battery trains", "battery_yard_handling": "Electric yard machines",
        "battery_long_freight": "Battery road trains"}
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


def listed(values) -> str:
    """A list as text, because the dashboard host does not keep lists inside a row. A gap is an empty place."""
    return ",".join("" if v is None or np.isnan(v) else f"{v:g}" for v in values)


def series(steps: pd.DataFrame, ids: dict, years: list[int]) -> list[dict]:
    """The curve in every year, one row for each site, kind of work and option. kt, per_t and capital_m hold one
    number a year, starting in year y0. A year with no step for that option holds a zero cut."""
    s = steps[steps.site_id.isin(ids) & steps.step_kt.gt(0.05)]
    out = []
    for (site, move, option), g in s.groupby(["site_id", "move", "option"], sort=False):
        g = g.set_index("year").reindex(range(int(g.year.min()), int(g.year.max()) + 1))
        kt = g.step_kt.fillna(0.0)
        out.append({"site": ids[site], "move": move, "option": option, "y0": int(g.index[0]),
                    "kt": listed(float(f"{q:.3g}") for q in kt), "per_t": listed(g.step_per_t.round()),
                    "capital_m": listed(float(f"{q:.3g}") for q in g.capital_m)})
    return sorted(out, key=lambda r: (r["site"], r["move"], r["option"]))


def parity(p: pd.DataFrame, ids: dict) -> list[dict]:
    """Renewable diesel price that matches the cost of electrifying, one row for each site and view, years held as text."""
    out = []
    for (site, view), g in p[p.site_id.isin(ids)].groupby(["site_id", "view"]):
        g = g.set_index("year").reindex(range(int(g.year.min()), int(g.year.max()) + 1))
        out.append({"site": ids[site], "view": view, "y0": int(g.index[0]), "price": listed(g.price.round(2)), "own_power": listed(g.own_power.round(2)),
                    "with_hybrids": listed(g.with_hybrids.round(2)), "ml": listed(float(f"{q:.3g}") for q in g.electric_ml)})
    return out


def ways(w: pd.DataFrame, firms: list[str], years: list[int]) -> list[dict]:
    """Average cost a tonne of each way of cutting, by company and year, with every site held open."""
    w = w[w.company.isin([*firms, "All companies"])]
    t = w.pivot_table(index=["company", "way", "view", "at_price"], columns="year", values="per_t").reindex(columns=years)
    return [dict(zip(t.index.names, k)) | {"per_t": listed(np.round(row.astype(float)))}
            for k, row in zip(t.index, t.to_numpy())]


def parts(every: pd.DataFrame) -> pd.DataFrame:
    """What makes up the cost of each option, A$ for each tonne engines stop emitting, averaged over sites."""
    e = every.assign(pv=(-every.gain / every.cost_yearly_m).where(every.cost_yearly_m.abs() > 1e-9)).dropna(subset=["pv"])
    rows = []
    for (move, option), g in e.groupby(["move", "option"]):
        kt = g.tail_kt.sum()
        one = {k: float((-g[k] / g.pv).sum() / kt * 1000) for k in PARTS}
        rows.append({"move": move, "option": option, "sites": len(g), "engine_kt": kt, "fuel": one["diesel"], "power": one["power"],
                     "machines": one["machines"] + one["chargers"], "works": one["site_works"] + one["early"],
                     "lost": one["lost_output"], "upkeep": one["upkeep"], "total": g.cost_yearly_m.sum() / kt * 1000,
                     "kept": g.net_kt.sum() / kt, "per_t": g.cost_yearly_m.sum() / g.net_kt.sum() * 1000})
    return pd.DataFrame(rows)


def anyway(steps: pd.DataFrame, paths: pd.DataFrame, year: int) -> float:
    """Thousand tonnes of the steps below zero that the model already has happening on current settings by then."""
    p = paths[paths.run.eq("current")]
    now = p[p.year.eq(2026)].set_index(["site_id", "move"])
    now = now.fossil_ml + now.renewable_ml + now.electric_ml
    then = p[p.year.eq(year)].set_index(["site_id", "move"])
    s = steps[steps.step_per_t.lt(0)]
    at = pd.MultiIndex.from_arrays([s.site_id, s.move.replace("large_mine", "large_haul")])
    share = {k: (then[c] / now.where(now > 1e-9)).fillna(0).clip(0, 1).reindex(at).fillna(0).to_numpy()
             for k, c in (("electric", "electric_ml"), ("hybrid", "hybrid_work_ml"))}
    done = np.where(s.option.eq("hybrid"), np.minimum(1, share["electric"] + share["hybrid"]), share["electric"])
    return float((s.step_kt * done).sum())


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
    sites.insert(2, "company", sites.site_id.map(pd.read_csv(proc / "macc_company.csv").set_index("site_id").company))
    p = macc.set_index("site_id")
    sites["supply"], sites["ef"], sites["price"] = sites.site_id.map(p.supply).map(SUPPLY), sites.site_id.map(p[f"ef_{year}"]), sites.site_id.map(p.price)
    sites["found"] = sites.site_id.map(p.found)
    ids = {k: i for i, k in enumerate(sites.site_id)}
    long, span = pd.read_parquet(proc / "macc_steps.parquet"), list(range(cfg["years"]["first"], cfg["years"]["last"] + 1))
    curves = {"macc_curve" + ("" if v == "economy" else "_owner") + ("" if d == "base" else f"_{d}"):
              series(long[long["view"].eq(v) & long.at_price.eq(d)], ids, span) for v in ("economy", "owner") for d in cfg["diesel"]}
    firms = list(sites.company.dropna().unique())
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
    names_ = [{"kind": "option", "key": k, "name": v} for k, v in NAMES.items()] + [{"kind": "move", "key": k, "name": v} for k, v in WORK.items()] \
        + [{"kind": "way", "key": k, "name": v} for k, v in WAYS.items()]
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
        "k_neg_sites": int(every_step.site_id[every_step.step_per_t < 0].nunique()),
        "k_neg_money": -every_step.step_cost_m[every_step.step_per_t < 0].sum(), "k_lowest": -every_step.step_per_t.min(),
        "k_neg_low_diesel": float(tests.set_index("test").upto_0["diesel_low"]) / 1000,
        "k_anyway_mt": anyway(every_step, pd.read_parquet(proc / "paths_site_moves.parquet"), year) / 1000,
        "k_fuel_worth": (reg["diesel_price"]["central"] - reg["transition_extras"]["excise"]) / 2.71 * 1000,
        "f_rio_trucks": float(rio["haul_trucks"])}
    clean_ = pd.read_csv(proc / "macc_fuel.csv")
    by_year, past = clean_.set_index("year"), clean_[clean_.sites_gl + clean_.outside_gl > reg["fuel_supply"]["hefa"]]
    first |= {**{f"r_price_{y}": float(by_year.price[y]) for y in (2026, 2030, 2035, 2040, 2050)}, "r_low_2050": float(by_year.low[2050]),
              "r_high_2050": float(by_year.high[2050]), "r_hefa_gone": int(past.year.min()), "r_hefa_gl": reg["fuel_supply"]["hefa"],
              "r_advanced_2050": float(by_year.atj[2050] + by_year.ft[2050]), "r_most": float(by_year.price.max()),
              "r_ahead": float(by_year.ahead_economy[year]), "r_all_2050": float(by_year.sites_gl[2050] + by_year.outside_gl[2050])}
    shown = parts(every[every.year.eq(year) & every["view"].eq("economy") & every.option.ne("renewable_diesel")])
    return {**curves, "macc_ways": ways(pd.read_parquet(proc / "macc_ways.parquet"), firms, span),
            "macc_parity": parity(pd.read_csv(proc / "macc_parity.csv"), ids), "macc_outlook": clean(pd.read_csv(proc / "macc_outlook.csv")), "macc_parts": clean(shown), "macc_fuel": clean(clean_),
            "macc_changes": clean(pd.read_csv(root / evid["macc_changes"])), "macc_sites": clean(sites), "macc_options": clean(opts), "macc_power": clean(pw),
            "macc_tests": clean(tests), "macc_names": names_, "site_facts": clean(facts(e, sites.set_index("site_id").asset)),
            "trucks_found": clean(found)}, {k: (float(v) if isinstance(v, (float, np.floating)) else int(v)) for k, v in first.items()}
