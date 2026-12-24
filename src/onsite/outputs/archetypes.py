"""Transport moves: how many vehicles do each kind of job, how far they go, how heavy they are and
how much fuel they burn. Moves are grouped into archetypes that share a way of decarbonising."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from onsite.economy.business_fleet import road_use

SURFACE = {"surface", "quarry", "waste", "bulk_port", "open_cut"}
UNDERGROUND = {"underground", "underground_coal"}
YARD = {"factory", "container_port", "airport", "feedlot"}


def site_fuel(master: pd.DataFrame, classes: pd.DataFrame, fixed: pd.Series | None = None) -> dict[str, float]:
    """Diesel in ML at named sites by where it is burnt. Mixed mines count half each way. fixed: share of a
    site's diesel that generators burn, which is left out."""
    if fixed is not None:
        master = master.assign(diesel_ml=master.diesel_ml * (1 - master.site_id.map(fixed).fillna(0.0)))
    c = classes.set_index("site_id").site_class
    d = master.assign(site_class=master.site_id.map(c))
    d["site_class"] = d.site_class.fillna(
        d.mine_type.where(d.mine_type.eq("open_cut")))
    ml = d.groupby("site_class").diesel_ml.sum()
    mixed = ml.get("mixed", 0.0) / 2
    rail = d[d.anzsic.astype(str).str[:2].eq("47")].road_rail_ml.sum()
    return {"surface": ml.reindex(list(SURFACE)).sum() + mixed,
            "underground": ml.reindex(list(UNDERGROUND)).sum() + mixed,
            "yard": ml.reindex(list(YARD)).sum(), "rail": rail}


def store_runs(links: pd.DataFrame, cfg: dict) -> dict[str, dict]:
    """City and country runs from distribution centre to store. Very long hauls are left out."""
    n = links[~links.long_haul]
    hours = n.round_trip_hours + cfg["turnaround_hours"]
    n = n.assign(day=n.round_trip_km / hours * cfg["truck_hours_per_day"])
    out = {}
    near = n.round_trip_km.lt(cfg["city_round_trip_km"])
    for name, g in (("near", n[near]), ("far", n[~near])):
        g = g.sort_values("day")
        at = g.trucks_busy.cumsum() / g.trucks_busy.sum()
        out[name] = {"vehicles": g.trucks_busy.sum(), "ml": g.diesel_kl_central.sum() / 1000,
                     "km": [float(g.day[at.ge(q)].iloc[0]) for q in (0.1, 0.5, 0.9)]}
    return out


def build(sites: pd.DataFrame, fuel: dict, road_site_ml: float, kinds: pd.DataFrame,
          runs: dict, offroad: dict, cfg: dict, biz: dict) -> pd.DataFrame:
    """One row per move. sites: vehicles by type and place at named sites. offroad: ML by sector."""
    use = road_use(kinds, biz["fuel_check"]).groupby(["type", "kind"])[["km", "ml"]].sum()
    n = kinds.groupby(["type", "kind"]).vehicles.sum()
    lists = {"transport": biz["fuel_check"]["transport_kinds"],
             "farm": biz["fuel_check"]["farm_kinds"]}
    everyone = list(kinds.kind.unique())
    named: dict[str, set] = {}
    for m in cfg["moves"].values():
        for t, k in m.get("business", {}).items():
            if k not in ("all", "other"):
                named.setdefault(t, set()).update(lists.get(k, k) if isinstance(k, str) else k)
    left = {t: use.km[t].sum() for t in use.index.unique("type")}
    share = cfg["truck_share_surface"]["central"]
    split = {"pit_haul": fuel["surface"] * share, "mine_support": fuel["surface"] * (1 - share),
             "ug_haul": fuel["underground"] * cfg["haul_share_underground"],
             "ug_crew": fuel["underground"] * cfg["crew_share_underground"],
             "trains": fuel["rail"]}
    rows = []
    for key, m in cfg["moves"].items():
        v = at_sites = sum(float(sites.get(x, 0.0)) for x in m.get("sites", {}).items())
        km = ml = 0.0
        for t, k in m.get("business", {}).items():
            pick = everyone if k == "all" else lists.get(k, k) if isinstance(k, str) else k
            if k == "other":
                pick = [x for x in everyone if x not in named.get(t, set())]
            have = [x for x in pick if (t, x) in n.index]
            count = n[t].reindex(have).sum()
            v += count
            if t in left:
                k_km = m["km_year"] * count if "km_year" in m else use.km[t].reindex(have).sum()
                if t == "buses" and k == "other":
                    k_km = left[t]           # what the bus operators leave
                left[t] -= k_km
                km += k_km
                rate = m.get("litres", biz["fuel_check"]["litres"][t])
                ml += k_km * rate / 100 / 1e6
        km_day = list(m["km"])
        if "stores" in m:
            r = runs[m["stores"]]
            v, ml, km_day = r["vehicles"], r["ml"], r["km"]
        elif km_day[1] == 0:
            km_day[1] = km / n_road(m, n, everyone, named, lists) / m["days"]
        if key in split:
            ml = split[key]
        if "road_trains" in m.get("sites", {}):
            ml += road_site_ml
        if "kl_each" in m:
            ml = (v - at_sites) * m["kl_each"] / 1000 + fuel["yard"]
        if "fuel" in m:
            ml = offroad[m["fuel"]]
        a = cfg["archetypes"][m["archetype"]]
        rows.append({
            "move": key, "name": m["name"], "archetype": m["archetype"], "archetype_name": a["name"],
            "energy": a["energy"], "vehicles": v, "km_low": km_day[0], "km_day": km_day[1],
            "km_high": km_day[2], "weight_low": m["weight"][0], "weight_t": m["weight"][1],
            "weight_high": m["weight"][2], "days": m["days"], "fuel_ml": ml,
            "litres_day": ml * 1e6 / v / m["days"],
            "km_basis": "Judgement" if "km_year" in m or m["km"][1] else "Model"})
    out = pd.DataFrame(rows)
    out["fuel_share"] = out.fuel_ml / out.fuel_ml.sum()
    out["vehicle_share"] = out.vehicles / out.vehicles.sum()
    return out


def n_road(m: dict, n: pd.Series, everyone: list, named: dict, lists: dict) -> float:
    """Road vehicles behind a move's kilometres, without those counted at named sites."""
    total = 0.0
    for t, k in m["business"].items():
        pick = everyone if k == "all" else [x for x in everyone if x not in named.get(t, set())] \
            if k == "other" else lists.get(k, k) if isinstance(k, str) else k
        total += n[t].reindex(pick).fillna(0).sum()
    return total


def from_files(proc: Path, folio: pd.DataFrame, controls: dict, cfg: dict, biz: dict,
               fixed: pd.Series | None = None) -> pd.DataFrame:
    text = {"anzsic": str}
    master = pd.read_csv(proc / "site_master_2024-25.csv", dtype=text)
    other = pd.read_csv(proc / "site_vehicles_other_2024-25.csv")
    fleet = pd.read_csv(proc / "site_fleet_2024-25.csv")
    # The same machine can work at a mine or in a factory yard, so counts are kept by place.
    place = {**dict.fromkeys(SURFACE | {"mixed"}, "surface"), **dict.fromkeys(YARD, "yard"),
             **dict.fromkeys(UNDERGROUND, "underground"), "published": "road"}
    sites = pd.concat([fleet.assign(place="surface"),
                       other.assign(place=other.site_class.map(place))])
    sites.loc[sites.type.str.startswith("ug_"), "place"] = "underground"
    sites.loc[sites.type.isin(["locomotives", "passenger_trains"]), "place"] = "rail"
    n = sites.groupby(["type", "place"]).central.sum()
    known = set(other[other.type.eq("locomotives")].facility)
    extra = folio[folio.type.eq("locomotives") & ~folio.group.isin(known)]["count"].sum()
    n.loc[("locomotives", "rail")] += extra
    trucks = set(other[other.type.eq("road_trains")].site_id)
    off = pd.DataFrame(controls["offroad_diesel_ml_fy2024"]).T.sum()
    return build(n.to_dict(), site_fuel(master, pd.read_csv(proc / "site_classes_2024-25.csv"), fixed),
                 float(master[master.site_id.isin(trucks)].road_rail_ml.sum()),
                 pd.read_csv(proc / "business_vehicles_by_kind_2026.csv"),
                 store_runs(pd.read_csv(proc / "network_deliveries_2026.csv"), cfg),
                 off.to_dict(), cfg, biz)


def by_archetype(moves: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    g = moves.groupby("archetype").agg(
        moves=("name", lambda s: "; ".join(s)), vehicles=("vehicles", "sum"),
        fuel_ml=("fuel_ml", "sum"), fuel_share=("fuel_share", "sum"),
        vehicle_share=("vehicle_share", "sum"), km_low=("km_day", "min"), km_high=("km_day", "max"),
        weight_low=("weight_t", "min"), weight_high=("weight_t", "max"))
    g = g.loc[[k for k in cfg["archetypes"] if k in g.index]].reset_index()
    for f in ("name", "energy", "why"):
        g[f] = g.archetype.map({k: v[f] for k, v in cfg["archetypes"].items()})
    g["energy_name"] = g.energy.map(cfg["energy"])
    g["kl_each"] = np.where(g.vehicles > 0, g.fuel_ml * 1000 / g.vehicles, 0.0)
    return g
