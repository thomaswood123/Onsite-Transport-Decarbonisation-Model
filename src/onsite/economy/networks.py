"""Named networks, store by store. First case: supermarket and BIG W deliveries."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

from onsite.economy.roads import Roads, xy

WEEKS = 52


def stores(places: pd.DataFrame, rules: dict, same_store_km: float) -> pd.DataFrame:
    """Stores of each network in OpenStreetMap, with double-mapped stores merged."""
    label = places.brand.fillna("") + "|" + places.name.fillna("")
    parts = []
    for network, r in rules.items():
        hit = places.shop.isin(r["shop"]) & label.str.contains(r["pattern"])
        if r.get("exclude"):
            hit &= ~label.str.contains(r["exclude"])
        p = places[hit].sort_values("area_sqm", ascending=False).reset_index(drop=True)
        pairs = cKDTree(xy(p.lat, p.lon)).query_pairs(same_store_km)
        p = p.drop(index={max(i) for i in pairs}).assign(network=network)
        small = (p.brand.fillna("") + "|" + p.name.fillna("")).str.contains(r["small"]) \
            if r.get("small") else False
        parts.append(p.assign(small_format=small))
    s = pd.concat(parts, ignore_index=True)
    s["site_id"] = "OSM-" + s.osm_id.astype(str)
    return s.rename(columns={"lat": "latitude", "lon": "longitude", "name": "store_name"})[[
        "site_id", "network", "store_name", "small_format", "area_sqm", "latitude", "longitude"]]


def eligible(s: pd.DataFrame, dc: pd.Series, qld_reach_lat: float) -> np.ndarray:
    """Stores a centre may serve. Queensland centres reach NSW only as far south as Laurieton,
    and NSW centres do not serve stores north of that line."""
    serves = dc.serves.split()
    ok = s.state.isin(serves).to_numpy()
    nsw, north = s.state.eq("NSW").to_numpy(), (s.latitude > qld_reach_lat).to_numpy()
    if "QLD" in serves:
        return ok & (~nsw | north)
    return ok & ~(nsw & north)


def assign(s: pd.DataFrame, dcs: pd.DataFrame, roads: Roads, a: dict) -> pd.DataFrame:
    """One row per store and product group, with the quickest eligible centre."""
    node = roads.snap(s.latitude, s.longitude, a["max_snap_km"])
    best: dict[str, pd.DataFrame] = {}
    for dc in dcs[dcs.role.isin(["ambient", "fresh", "both", "general"])].itertuples():
        use = eligible(s, dc, a["qld_reach_lat"]) & s.network.eq(dc.network).to_numpy()
        use &= node >= 0
        idx = np.flatnonzero(use)
        if not len(idx):
            continue
        origin = roads.snap([dc.latitude], [dc.longitude], a["max_snap_km"])[0]
        hours, km = roads.round_trip(int(origin), node[idx])
        for role in ["ambient", "fresh"] if dc.role == "both" else [dc.role]:
            t = best.setdefault(role, pd.DataFrame(
                {"hours": np.inf, "km": np.nan, "dc_id": None}, index=s.index))
            win = hours < t.hours.to_numpy()[idx]
            t.loc[s.index[idx[win]], ["hours", "km", "dc_id"]] = np.array(
                [hours[win], km[win], [dc.dc_id] * win.sum()], dtype=object).T
    long = pd.concat([t.assign(product=r, site_id=s.site_id) for r, t in best.items()])
    long = long[long.dc_id.notna()]
    return long.astype({"hours": float, "km": float}).rename(
        columns={"hours": "round_trip_hours", "km": "round_trip_km"})


def deliveries(s: pd.DataFrame, links: pd.DataFrame, woolworths_per_week: float,
               a: dict) -> pd.DataFrame:
    """Weekly truckloads per store. Woolworths Group's published total covers supermarkets and
    BIG W; Coles is given the same rate per store."""
    weight = pd.Series(np.where(s.small_format, a["small_store_weight"], 1.0), index=s.site_id)
    group = s.set_index("site_id").network.isin(["Woolworths", "BIG W"])
    rate = woolworths_per_week / weight[group].sum()
    share = {"ambient": a["ambient_share"], "fresh": 1 - a["ambient_share"], "general": 1.0}
    d = links.copy()
    d["trips_per_week"] = d.site_id.map(weight) * rate * d["product"].map(share)
    d["truck_km_per_year"] = d.trips_per_week * WEEKS * d.round_trip_km
    hours = d.trips_per_week * (d.round_trip_hours + a["turnaround_hours"])
    d["trucks_busy"] = hours / a["truck_hours_per_week"]
    d["long_haul"] = d.round_trip_km > a["long_haul_round_trip_km"]
    for k, litres in a["litres_per_100km"].items():
        d[f"diesel_kl_{k}"] = d.truck_km_per_year * litres / 100 / 1000
    return d


def by_centre(dcs: pd.DataFrame, d: pd.DataFrame) -> pd.DataFrame:
    """Totals per centre. Long-haul supply is left out: rail, sea and road trains are likely
    there, so truckloads and trucks are not known."""
    near = d[~d.long_haul]
    g = near.groupby("dc_id").agg(
        trips_per_week=("trips_per_week", "sum"), trucks_busy=("trucks_busy", "sum"),
        truck_km_per_year=("truck_km_per_year", "sum"), diesel_kl_low=("diesel_kl_low", "sum"),
        diesel_kl=("diesel_kl_central", "sum"), median_round_trip_km=("round_trip_km", "median"))
    g["stores"] = d.groupby("dc_id").site_id.nunique()
    g["long_haul_stores"] = d[d.long_haul].groupby("dc_id").site_id.nunique()
    return dcs.merge(g.reset_index(), on="dc_id", how="left")
