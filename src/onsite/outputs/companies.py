"""What each company has to do at each of its sites to follow a policy run: when a mine converts, how many
machines change by when, the power and clean fuel it needs, and how that compares with its public plans."""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pandas as pd

from onsite.policy.mines import owner

YEARS = [2026, 2030, 2035, 2040, 2045, 2050]
UG = {"ug_trucks": "ug_haul", "ug_loaders": "ug_haul", "ug_drills": "ug_haul", "ug_support": "ug_crew",
      "ug_coal": "ug_crew"}
RAIL = {"locomotives", "passenger_trains"}
KINDS = {"thermal": "Coal mine", "metallurgical": "Coal mine", "iron": "Iron ore mine", "gold": "Gold mine",
         "lithium": "Lithium mine", "bauxite": "Bauxite mine", "power": "Power station"}


def company(emitter, site_id: str, cfg: dict, names: dict) -> dict[str, float]:
    """Parent groups of a site, with shares. names: config/companies.yaml. A site's own entry wins."""
    if site_id in names["sites"]:
        return names["sites"][site_id]
    text = emitter if isinstance(emitter, str) else ""
    for words, group in names["emitters"].items():
        if words in text.upper():
            return {group: 1.0}
    who = owner(text, cfg)
    return {re.sub(r"\s*\b(Pty\.?|Ltd\.?|Limited|Proprietary)(?=\s|$)", "", k).strip(" .,"): v for k, v in who.items()}


def job(kind: str, site_moves: set) -> str | None:
    """The kind of work a machine at a site does, among those the site has fuel for."""
    if kind in UG:
        want = [UG[kind], "ug_haul", "ug_crew"]
    elif kind in RAIL:
        want = ["trains"]
    elif kind == "road_trains":
        want = ["long_freight"]
    elif kind == "haul_trucks":
        want = ["large_haul", "pit_haul", "ug_haul"]
    else:
        want = ["mine_support", "yard_handling", "pit_haul"]
    return next((w for w in want if w in site_moves), None)


def machines(proc: Path, moves: pd.DataFrame, names: dict[str, str]) -> pd.DataFrame:
    """Machines at each site by type, and how many run on batteries by year in each run."""
    a = pd.read_csv(proc / "site_fleet_2024-25.csv")[["site_id", "type", "low", "central", "high"]]
    b = pd.read_csv(proc / "site_vehicles_other_2024-25.csv")[["site_id", "type", "low", "central", "high"]]
    v = pd.concat([a, b[~b.site_id.isin(a.site_id)]], ignore_index=True)
    have = moves.groupby("site_id").move.agg(set)
    v = v[v.site_id.isin(have.index)]
    v["move"] = [job(t, have[s]) for s, t in zip(v.site_id, v.type)]
    v = v[v.move.notna()]
    w = moves.pivot_table(index=["site_id", "move"], columns=["run", "year"], values="battery")
    at = pd.MultiIndex.from_frame(v[["site_id", "move"]])
    for run, tag in (("net_zero", "z"), ("current", "c")):
        for y in YEARS[1:]:
            v[f"{tag}{y}"] = (v.central.to_numpy() * w[run, y].reindex(at).fillna(0).to_numpy()).round(1)
    v["name"] = v.type.map(names).fillna(v.type.str.replace("_", " ").str.capitalize())
    # Fuel with no machine count, such as locomotives at most railways and generators.
    seen = set(zip(v.site_id, v.move))
    rest = moves[moves.run.eq("net_zero") & moves.year.eq(2026)]
    rest = rest[np.array([k not in seen for k in zip(rest.site_id, rest.move)]) & rest.today_ml.gt(0.05)]
    label = {"trains": "Locomotives, not counted", "fixed": "Generators, pumps and other plant",
             "long_freight": "Road trains, not counted", "ug_crew": "Underground light vehicles, not counted",
             "ug_haul": "Underground trucks and loaders, not counted", "mine_support": "Support machines, not counted",
             "yard_handling": "Yard machines, not counted", "pit_haul": "Haul trucks, not counted"}
    r = rest[["site_id", "move"]].assign(type=rest.move, name=rest.move.map(label))
    return pd.concat([v, r], ignore_index=True)


def first_cost(moves: pd.DataFrame, count: pd.DataFrame, starts: pd.DataFrame, a: dict, trucks: pd.Series,
               site_ml: pd.Series) -> pd.Series:
    """Extra up-front cost against diesel to 2050 in the net zero run, A$ million: dearer machines, chargers and
    site works, counted once when each machine first changes. Later replacements are left out."""
    v, con = a["vehicle_costs"], a["site_conversion"]
    n = count.groupby(["site_id", "move"]).central.sum()
    z = moves[moves.run.eq("net_zero")].pivot(index=["site_id", "move"], columns="year", values="battery")
    more = z.reindex(n.index).fillna(0).diff(axis=1).fillna(0).clip(lower=0).mul(n, axis=0)
    out = {}
    for (site, move), row in more.iterrows():
        total = 0.0
        for y, m in row.items():
            t = y - 2 - 2026                                        # middle of the five years
            if move == "large_haul":
                extra = a["haul_truck_price_battery"]["central"] * (1 - a["haul_truck_price_battery_fall"]["central"]) ** max(t, 0)
                extra = extra * (1 + a["haul_extra_trucks"]["central"]) - a["haul_truck_price_diesel"]["central"]
                total += m * (extra + a["haul_charging"]["central"])
            elif move in v:                                          # generators and pumps have no price here
                c = v[move]
                total += m * (c["price"] * c.get("extra_named", c["extra"])[1] * (1 - c["fall"]) ** max(t, 0) + c["charger"]) / 1000
        out[site, move] = total
    cost = pd.Series(out).groupby(level=0).sum()
    s = starts[starts.run.eq("net_zero")].set_index("site_id")
    works = (con["works_fixed"] + con["works_per_ml"] * site_ml.reindex(s.index)) * s.chance
    return cost.add(works, fill_value=0.0)


def depots(proc: Path, names: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Supermarket distribution centres: store delivery trucks follow the national path for their kind of work."""
    c = pd.read_csv(proc / "network_centres_2026.csv")
    n = pd.read_csv(proc / "paths_national.csv")
    n = n[n.move.isin(["city_stores", "country_stores"]) & n.run.isin(["current", "net_zero"]) & n.year.isin(YEARS)]
    n = n.groupby(["run", "move", "year"])[["work", "battery", "emissions_kt", "power_gwh", "renewable_ml",
                                            "all_diesel_ml"]].sum()
    c["move"] = np.where(c.median_round_trip_km.gt(300), "country_stores", "city_stores")
    rows, trucks = [], []
    for r in c.itertuples():
        base = n.loc[("current", r.move, 2026)]
        ml = r.diesel_kl / 1000
        q = {"site_id": f"DC-{r.dc_id}", "asset": f"{r.network} {r.dc_name} distribution centre",
             "company": names["networks"].get(r.network, r.network), "share": 1.0, "others": "", "state": None,
             "diesel_ml": ml, "kind": "Distribution centre", "big": False, "main": r.move, "last_known": False,
             "trucks": np.nan, "machines": r.trucks_busy, "cost_m": np.nan}
        v = {"site_id": q["site_id"], "move": r.move, "type": "delivery_trucks", "name": "Store delivery trucks",
             "low": np.nan, "central": r.trucks_busy, "high": np.nan}
        for run, tag in (("net_zero", "z"), ("current", "c")):
            for y in YEARS:
                at = n.loc[(run, r.move, y)]
                q[f"{tag}{y}"] = ml * at.emissions_kt / base.all_diesel_ml
                v[f"{tag}{y}"] = round(r.trucks_busy * at.battery / at.work, 1)
                if run == "net_zero" and y in (2035, 2050):
                    q[f"gwh{y}"], q[f"fuel{y}"] = (ml * at[k] / base.all_diesel_ml for k in ("power_gwh", "renewable_ml"))
        rows.append(q)
        trucks.append(v)
    return pd.DataFrame(rows), pd.DataFrame(trucks).drop(columns=["z2026", "c2026"])


def step(r, rules: dict) -> tuple[str, float | None]:
    """The main thing to do at a site, and by when."""
    if r.big:
        if r.chance >= 0.5:
            swap = " with battery swap" if r.option == "swap" else ""
            late = f", most likely between {r.early:.0f} and {r.late:.0f}" if r.late > r.early else ""
            return f"Convert the whole mine{swap}{late}", r.year
        if r.last_year < 2045:
            return "Closes too soon to convert. Run trucks to the end on a rising share of renewable diesel", r.last_year
        return "On the line. A change in price, power cost or closing date would decide it", None
    lead = r["main"]
    text = {"trains": "Buy only battery or overhead-line locomotives", "pit_haul": "Convert the pit when haul trucks fall due",
            "mine_support": "Buy only battery or cable support machines", "ug_haul": "Buy only battery underground trucks and loaders",
            "ug_crew": "Buy only battery crew vehicles", "yard_handling": "Buy only electric yard machines",
            "long_freight": "Buy only electric prime movers",
            "city_stores": "Buy only electric delivery trucks", "country_stores": "Buy only electric delivery trucks", "fixed": "Move generators and pumps to grid power, solar and batteries"}
    return text.get(lead, "Replace diesel plant as it falls due"), rules.get(lead)


def build(proc: Path, evidence: Path, cfg: dict, mines_cfg: dict, names: dict, a: dict,
          type_names: dict[str, str]) -> dict[str, pd.DataFrame]:
    """Tables for the company view: one row per site, one per machine type, and public plans."""
    master = pd.read_csv(proc / "site_master_2024-25.csv").set_index("site_id")
    p = pd.read_parquet(proc / "paths_site_moves.parquet")
    p["today_ml"] = p.groupby(["site_id", "move", "run"]).fossil_ml.transform("first") \
        + p.groupby(["site_id", "move", "run"]).renewable_ml.transform("first") \
        + p.groupby(["site_id", "move", "run"]).electric_ml.transform("first")
    p["battery"] = (p.electric_ml / p.today_ml.where(p.today_ml > 1e-9)).fillna(0).clip(0, 1)
    v = machines(proc, p, type_names)
    starts = pd.read_csv(proc / "mines_starts.csv")
    ends = pd.read_csv(proc / "site_closures.csv").set_index("site_id")
    big = pd.read_csv(proc / "mines_sites.csv").set_index("site_id")
    total = p.groupby(["site_id", "run", "year"])[["fossil_ml", "renewable_ml", "power_gwh", "emissions_t"]].sum()
    t = pd.DataFrame(index=p.site_id.unique())
    t["asset"] = master.facility.reindex(t.index)
    t["state"] = master.state.reindex(t.index)
    who = [company(master.responsible_emitter.get(s), s, mines_cfg, names) for s in t.index]
    t["company"] = [next(iter(w)) for w in who]
    t["share"] = [next(iter(w.values())) for w in who]
    t["others"] = [", ".join(f"{k} {100 * q:.0f}%" for k, q in w.items() if k != next(iter(w))) for w in who]
    t["diesel_ml"] = p[p.run.eq("current") & p.year.eq(2026)].groupby("site_id").today_ml.sum()
    z, c = total.xs("net_zero", level="run"), total.xs("current", level="run")
    for y in YEARS:
        t[f"z{y}"] = z.emissions_t.xs(y, level="year") / 1000
        t[f"c{y}"] = c.emissions_t.xs(y, level="year") / 1000
    for y in (2035, 2050):
        t[f"gwh{y}"] = z.power_gwh.xs(y, level="year")
        t[f"mw{y}"] = t[f"gwh{y}"] * 1000 / 8760 / a["transition_extras"]["load_factor"]
        t[f"fuel{y}"] = z.renewable_ml.xs(y, level="year")
    t["mw_peak"] = z.power_gwh.groupby("site_id").max() * 1000 / 8760 / a["transition_extras"]["load_factor"]
    t["big"] = t.index.isin(big.index)
    t["kind"] = ends.kind.reindex(t.index).map(KINDS)
    code = master.anzsic.astype(str).reindex(t.index)
    t["kind"] = t.kind.fillna(pd.Series(np.where(code.str.lstrip("0").str[:1].isin(["6", "7", "8", "9"]) & code.str.lstrip("0").str.len().le(3),
                                                 "Mine or quarry", "Other site"), t.index))
    t.loc[code.str[:2].eq("47"), "kind"] = "Railway"
    t["last_year"] = np.where(t.index.isin(big.index), big.last_year.reindex(t.index), ends.shut_by.reindex(t.index))
    t["last_known"] = ends.known.reindex(t.index).eq(True)
    for run, tag in (("net_zero", ""), ("current", "now_")):
        s = starts[starts.run.eq(run)].set_index("site_id")
        for k in ("chance", "year", "early", "late", "option"):
            t[tag + k] = s[k].reindex(t.index)
    t["trucks"] = v[v.type.eq("haul_trucks")].groupby("site_id").central.sum()
    t["machines"] = v.groupby("site_id").central.sum()
    t["main"] = p[p.run.eq("current") & p.year.eq(2026)].sort_values("today_ml").groupby("site_id").move.last()
    # The year from which a sales rule leaves no diesel choice for each kind of work.
    rules = {}
    for q in cfg["net_zero"]:
        for m, points in q.get("standards", {}).items():
            rules[m] = next((y for y, s in sorted(points.items()) if s >= 0.9), None)
        if "fixed_electric" in q:
            rules["fixed"] = max(q["fixed_electric"])
    # Distribution centres have no site record, so they join here.
    t = t.rename_axis("site_id").reset_index()
    t["cost_m"] = t.site_id.map(first_cost(p, v, starts, a, t.trucks, t.set_index("site_id").diesel_ml)).fillna(0.0)
    dc, lorries = depots(proc, names)
    load = a["transition_extras"]["load_factor"]
    for y in (2035, 2050):
        dc[f"mw{y}"] = dc[f"gwh{y}"] * 1000 / 8760 / load
    dc["mw_peak"] = dc[["mw2035", "mw2050"]].max(axis=1)
    t, v = pd.concat([t, dc], ignore_index=True), pd.concat([v, lorries], ignore_index=True)
    act = [step(r, rules) for _, r in t.iterrows()]
    t["action"], t["by"] = [x[0] for x in act], [x[1] for x in act]
    facts = pd.read_csv(evidence)
    return {"assets": t, "machines": v, "plans": facts}


def tables(built: dict[str, pd.DataFrame], least_ml: float) -> dict[str, pd.DataFrame]:
    """The three dashboard tables, for companies above a size, plus one row of totals for each company."""
    t, v, facts = built["assets"], built["machines"], built["plans"]
    big = t.groupby("company").diesel_ml.sum()
    t = t[t.company.isin(big.index[big >= least_ml]) & t.diesel_ml.gt(0.05)].copy()
    t["converts"] = t.big & t.chance.ge(0.5)
    v = v[v.site_id.isin(t.site_id)]
    for y in (2030, 2035, 2040, 2050):
        t[f"e{y}"] = t.site_id.map(v.groupby("site_id")[f"z{y}"].sum())
        t[f"n{y}"] = t.site_id.map(v.groupby("site_id")[f"c{y}"].sum())
    t["machines"] = t.machines.where(t.machines > 0)
    t["cost_m"] = t.cost_m.where(t.cost_m > 0.05)
    t["last_year"] = t.last_year.where(t.last_year.le(2055))
    adds = ["diesel_ml", *[f"{k}{y}" for k in "zc" for y in YEARS], "machines", "e2030", "e2035", "e2040", "e2050",
            "n2050", "mw_peak", "fuel2050", "cost_m", "converts"]
    c = t.groupby("company")[adds].sum().assign(sites=t.groupby("company").size()).reset_index()
    c = c.merge(facts.groupby("company").size().rename("plans"), left_on="company", right_index=True, how="left")
    c["plans"] = c.plans.fillna(0)
    show = ["site_id", "company", "asset", "share", "others", "state", "kind", "diesel_ml", "last_year", "last_known", "action",
            "by", "early", "late", "converts", "now_chance", "machines", "e2030", "e2035", "e2040", "e2050", "n2050",
            *[f"{k}{y}" for k in "zc" for y in YEARS], "mw_peak", "fuel2050", "cost_m"]
    t = t.sort_values(["company", "diesel_ml"], ascending=[True, False])[show]
    parts = v[["site_id", "name", "low", "central", "high", *[f"z{y}" for y in YEARS[1:]], "c2050"]]
    facts = facts[["company", "asset", "topic", "what", "amount", "year", "status", "source_name", "url"]]
    return {"co_totals": c.sort_values("diesel_ml", ascending=False).round(3), "co_assets": t.round(3),
            "co_machines": parts.round(2), "co_plans": facts}
