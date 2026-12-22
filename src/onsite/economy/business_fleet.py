"""Vehicles run by businesses, for every business premises.

Counts of businesses by industry class and size (ABS) are multiplied by vehicle rates for each kind
of business. Each vehicle type is scaled to its control total by state. Vehicles are then shared
among mapped premises, premises placed by area, and home-based businesses, which stay area totals.
Each premises gets the number expected for a business of its kind, not a count of its own fleet.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from onsite.economy.premises import DIVISIONS, SIZES
from onsite.sites.locate import state_of

LARGE = "200+"


def class_counts(path: str | Path) -> pd.DataFrame:
    """Businesses at the end of the latest year by state, four-digit class and size (ABS 8165)."""
    d = pd.read_excel(path, sheet_name="Table 1", header=None).iloc[6:, [0, 1, *range(27, 32)]]
    d.columns = ["state", "code", *["none", "1-4", "5-19", "20-199", "200+"]]
    d = d[d.state.notna() & pd.to_numeric(d.code, errors="coerce").notna()]
    d = d.assign(code=d.code.astype(int), **{s: d[s].astype(float) for s in SIZES})
    names = {"New South Wales": "NSW", "Victoria": "VIC", "Queensland": "QLD",
             "South Australia": "SA", "Western Australia": "WA", "Tasmania": "TAS",
             "Northern Territory": "NT", "Australian Capital Territory": "ACT"}
    d["state"] = d.state.map(names)
    return d[d.state.notna()].reset_index(drop=True)


def division(code: int) -> str | None:
    return next((d for k, d in reversed(DIVISIONS.items()) if code // 100 >= k), None)


def kind(code: int, kinds: dict) -> str | None:
    return next((k for k, v in kinds.items() if code not in v.get("exclude", [])
                 and any(a <= code <= b for a, b in v["anzsic"])), None)


def large_workers(classes: pd.DataFrame, jobs: pd.Series, cfg: dict) -> pd.Series:
    """Workers in an average business of 200 or more, so that each division's jobs add up."""
    n = classes.groupby("division")[SIZES].sum()
    small = sum(n[s] * w for s, w in cfg["workers"].items())
    lo, hi = cfg["workers_200_limits"]
    return ((jobs - small) / n[LARGE]).reindex(n.index).clip(lo, hi).fillna(lo)


def per_business(classes: pd.DataFrame, big: pd.Series, cfg: dict) -> pd.DataFrame:
    """Unscaled vehicles per business by state, division and size: the average over the kinds of
    business found in that state and division."""
    rows = []
    for s in SIZES:
        w = classes.division.map(big) if s == LARGE else cfg["workers"][s]
        v = pd.DataFrame({t: classes.kind.map({k: x["rate"][i] for k, x in cfg["kinds"].items()})
                          for i, t in enumerate(cfg["types"])})
        v = v.mul(w ** classes.kind.map({k: x["scale"] for k, x in cfg["kinds"].items()}), axis=0)
        t = v.mul(classes[s], axis=0).assign(n=classes[s], state=classes.state,
                                             division=classes.division, size=s)
        rows.append(t.groupby(["state", "division", "size"]).sum())
    out = pd.concat(rows)
    return out[cfg["types"]].div(out.n.where(out.n > 0), axis=0).fillna(0)


def public_vehicles(classes: pd.DataFrame, big: pd.Series, jobs: pd.DataFrame,
                    cfg: dict) -> pd.DataFrame:
    """Vehicles for general government, which ABS business counts leave out. By SA2 and division,
    from jobs that no counted business explains."""
    n = classes.groupby("division")[SIZES].sum()
    counted = sum(n[s] * w for s, w in cfg["workers"].items()) + n[LARGE] * big
    out, block = [], cfg["public_block_workers"]
    for d, k in cfg["public"].items():
        gap = max(0.0, jobs[d].sum() - counted.get(d, 0.0))
        if not gap:
            continue
        v = cfg["kinds"][k]
        per_job = np.array(v["rate"]) * block ** v["scale"] / block
        share = jobs[d] / jobs[d].sum()
        out.append(pd.DataFrame(np.outer(share * gap, per_job), columns=cfg["types"])
                   .assign(sa2_code=jobs.index, division=d))
    return pd.concat(out, ignore_index=True)


def controls(census: pd.DataFrame, counted: dict, cfg: dict) -> pd.DataFrame:
    """Target by state and type. counted holds trucks already at named sites and store networks,
    by state, which are taken off."""
    first = census.postcode.astype(str).str.zfill(4)
    c = census.assign(state=[postcode_state(p) for p in first])
    out = {}
    for t, v in cfg["controls"].items():
        if "census" in v:
            out[t] = c[c.servo_class.isin(v["census"])].groupby("state").no_vehicles.sum() \
                * v["share"]
        elif t == "cars":
            p = c[c.servo_class.eq("passenger")].groupby("state").no_vehicles.sum()
            out[t] = p / p.sum() * v["total"]
        if t in counted and t in out:
            out[t] = out[t].sub(counted[t], fill_value=0).clip(lower=0)
    return pd.DataFrame(out).drop(index=["other"], errors="ignore")


def postcode_state(p: str) -> str:
    n = int(p) if p.isdigit() else -1
    if 200 <= n < 300 or 2600 <= n <= 2618 or 2900 <= n <= 2920:
        return "ACT"
    if 800 <= n < 1000:
        return "NT"
    return {"1": "NSW", "2": "NSW", "3": "VIC", "8": "VIC", "4": "QLD", "9": "QLD", "5": "SA",
            "6": "WA", "7": "TAS"}.get(p[0], "other")


def premises_weights(p: pd.DataFrame, cfg: dict, rates: pd.DataFrame) -> pd.DataFrame:
    """How many vehicles of each type a premises is likely to have beside others in its division.
    The kind of business sets it, and floor area on the map adjusts it."""
    tag = p.tag.fillna("").str.split("=").str[-1]
    to_kind = {x: k for k, xs in cfg["tags"].items() for x in xs}
    k = tag.map(to_kind)
    # In transport the name is often clearer than the map label.
    for name, pattern in cfg["transport_names"].items():
        hit = p.division.eq("I") & k.ne("none") & p.name.fillna("").str.lower().str.contains(pattern)
        k = k.mask(hit, name)
    # A kind only applies in its own industry. A glazier tagged as a hardware store is a glazier.
    fits = {(name, division(a)) for name, v in cfg["kinds"].items()
            for lo, hi in v["anzsic"] for a in range(lo, hi + 1)}
    k = k.where([x == "none" or (x, d) in fits for x, d in zip(k, p.division)])
    typical = pd.DataFrame({name: np.array(v["rate"]) * 9.5 ** v["scale"]
                            for name, v in cfg["kinds"].items()}, index=cfg["types"]).T
    typical.loc["none"] = 0.0
    w = typical.reindex(k).reset_index(drop=True)
    w.index = p.index
    # No kind known: the average for the division, for a business of 5 to 19 workers.
    mean = rates.xs("5-19", level="size").groupby("division").mean()
    fill = mean.reindex(p.division.map(lambda d: d if d in mean.index else "S"))
    fill.index = p.index
    w[k.isna()] = fill[k.isna()]
    area = pd.to_numeric(p.area_sqm).where(lambda a: a > 0)
    area = area.where(p.division.isin(cfg["area_matters"]))
    middle = area.groupby([p.division, tag]).transform("median")
    size = (area / middle).pow(0.5).clip(0.3, 4).fillna(1.0)
    w = w.mul(size, axis=0)
    trucks = ["rigid_trucks", "articulated_trucks", "forklifts"]
    w.loc[p.network.notna(), trucks] = 0.0          # store deliveries are modelled elsewhere
    w.loc[p.named_site_id.notna(), ["forklifts", "construction_machines", "tractors"]] = 0.0
    k = k.fillna("average")
    limit = k.map(cfg["cap_workers"]).fillna(p.division.map(cfg["cap_workers"])) \
        .fillna(cfg["cap_workers"]["other"]).astype(float)
    return w.assign(kind=k, cap=(limit / 9.5) ** 0.9)


def share_out(totals: pd.DataFrame, p: pd.DataFrame, weights: pd.DataFrame, room: pd.DataFrame,
              area: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Shares vehicles by area and division among the premises there, up to the room each has.
    Returns vehicles by premises and whatever had no premises, or no room, to go to."""
    types = list(totals.columns)
    group = [p[area], p.division]
    keys = pd.MultiIndex.from_arrays(group, names=totals.index.names)
    out = pd.DataFrame(0.0, index=p.index, columns=types)
    left = totals.copy()
    for _ in range(6):
        w = weights[types].where(room - out > 1e-9, 0.0)
        sums = w.groupby(group).transform("sum")
        add = (w / sums.where(sums > 0)).fillna(0.0) * left.reindex(keys).fillna(0.0).to_numpy()
        out = np.minimum(out + add, room)
        placed = out.groupby(group).sum()
        placed.index.names = totals.index.names
        left = totals.sub(placed.reindex(totals.index).fillna(0.0)).clip(lower=0)
    return out, left


def build(classes: pd.DataFrame, cov: pd.DataFrame, premises: pd.DataFrame, stat: pd.DataFrame,
          jobs: pd.DataFrame, census: pd.DataFrame, counted: dict, cfg: dict,
          home_based: list[str]) -> dict[str, pd.DataFrame]:
    """jobs: SA2 by division."""
    types = cfg["types"]
    classes = classes.assign(division=classes.code.map(division),
                             kind=[kind(c, cfg["kinds"]) for c in classes.code])
    big = large_workers(classes, jobs.sum(), cfg)
    rate = per_business(classes, big, cfg)

    # Businesses by SA2, division, size and where they are: home, placed by area, or mapped.
    c = cov[cov.division.notna()].copy()
    c["state"] = state_of(c.sa2_code)
    parts = []
    for s in SIZES:
        n, put = c[s].astype(float), c[f"to_place_{s}"].astype(float)
        home = n.where(((s == "none") & c.division.ne("A"))
                       | ((s == "1-4") & c.division.isin(home_based)), 0.0)
        parts.append(pd.DataFrame({
            "sa2_code": c.sa2_code, "state": c.state, "division": c.division, "size": s,
            "home": home, "placed": put, "mapped": (n - home - put).clip(lower=0)}))
    b = pd.concat(parts, ignore_index=True)
    r = rate.reindex(pd.MultiIndex.from_frame(b[["state", "division", "size"]])).fillna(0.0)
    r.index = b.index
    pub = public_vehicles(classes, big, jobs, cfg)
    pub["state"] = state_of(pub.sa2_code)

    # Scale every type to its control, state by state where the control has states.
    raw = r.mul(b.home + b.placed + b.mapped, axis=0).groupby(b.state).sum() \
        .add(pub.groupby("state")[types].sum(), fill_value=0)
    want = controls(census, counted, cfg)
    scale = pd.DataFrame(index=raw.index)
    for t in types:
        if t in want:
            scale[t] = want[t] / raw[t]
        else:
            done = counted[t].sum() if t in counted else 0
            scale[t] = (cfg["controls"][t]["total"] - done) / raw[t].sum()
    scale = scale.fillna(0.0)
    r = r * scale.reindex(b.state).to_numpy()
    pub[types] = pub[types] * scale.reindex(pub.state).to_numpy()

    w = premises_weights(premises, cfg, rate)
    p = premises.assign(state=state_of(premises.sa2_code.fillna("0")))
    # No site holds more than a business of its kind with cap_workers would run.
    room = w[types].mul(w.cap, axis=0) * scale.reindex(p.state).fillna(0.0).to_numpy()
    # Businesses of 200 or more run depots across the state, so theirs are spread state-wide.
    large = b["size"].eq(LARGE)
    here = r[~large].mul(b.mapped[~large], axis=0).assign(
        sa2_code=b.sa2_code, division=b.division)
    here = pd.concat([here, pub[["sa2_code", "division", *types]]]) \
        .groupby(["sa2_code", "division"])[types].sum()
    wide = r[large].mul((b.mapped + b.placed + b.home)[large], axis=0) \
        .groupby([b.state, b.division]).sum()
    a1, left1 = share_out(here, p, w, room, "sa2_code")
    a2, left2 = share_out(wide, p, w, room - a1, "state")
    # Vehicles with no premises in their SA2 try the rest of the state before staying area totals.
    left1s = left1.groupby([left1.index.get_level_values(0).map(
        lambda x: state_of(pd.Series([x]))[0]).rename("state"), "division"]).sum()
    a3, left3 = share_out(left1s, p, w, (room - a1 - a2).clip(lower=0), "state")
    sites = pd.concat([premises[["site_id"]], w[["kind"]], a1 + a2 + a3], axis=1)

    # Premises placed by area: the rate for their size.
    q = stat.rename(columns={"employees": "size"}).copy()
    q["state"] = state_of(q.sa2_code)
    rs = (rate * scale.reindex(rate.index.get_level_values("state")).to_numpy())
    v = rs.reindex(pd.MultiIndex.from_frame(q[["state", "division", "size"]])).fillna(0.0)
    v.loc[q["size"].eq(LARGE).to_numpy()] = 0.0   # already spread state-wide
    v.index = q.index
    by_block = pd.concat([q, v.mul(q.businesses, axis=0)], axis=1)
    home = r.mul(b.home, axis=0).where(~large, 0.0).groupby([b.sa2_code, b.division]).sum()
    lost = pd.concat([left2, left3]).groupby(level=1).sum()

    where = pd.DataFrame({
        "mapped": sites[types].sum(), "placed_by_area": by_block[types].sum(),
        "home_based": home.sum(), "not_placed": lost.sum()})
    kinds = national(classes, big, scale, pub, cfg)
    # The class table and the small-area table differ by up to 2%. The controls fix the total.
    kinds["vehicles"] *= kinds.type.map(where.sum(axis=1) / kinds.groupby("type").vehicles.sum())
    return {"sites": sites, "blocks": by_block, "home": home.reset_index(), "where": where,
            "kinds": kinds, "scale": scale, "want": want}


def national(classes: pd.DataFrame, big: pd.Series, scale: pd.DataFrame, pub: pd.DataFrame,
             cfg: dict) -> pd.DataFrame:
    """Businesses and vehicles by kind of business and size, for the checks."""
    rows = []
    for s in SIZES:
        w = classes.division.map(big) if s == LARGE else pd.Series(cfg["workers"][s],
                                                                   index=classes.index)
        for i, t in enumerate(cfg["types"]):
            q = classes.kind.map({k: x["rate"][i] for k, x in cfg["kinds"].items()})
            z = w ** classes.kind.map({k: x["scale"] for k, x in cfg["kinds"].items()})
            rows.append(pd.DataFrame({
                "kind": classes.kind, "division": classes.division, "size": s, "type": t,
                "businesses": classes[s],
                "vehicles": classes[s] * q * z * classes.state.map(scale[t])}))
    out = pd.concat(rows).groupby(["kind", "division", "size", "type"]).sum().reset_index()
    names = cfg["public"]
    extra = pub.groupby("division")[cfg["types"]].sum().stack().rename("vehicles").reset_index()
    extra.columns = ["division", "type", "vehicles"]
    extra = extra.assign(kind=extra.division.map(names), size="public", businesses=0.0)
    return pd.concat([out, extra[extra.vehicles > 0]], ignore_index=True)


ROAD = ["light_commercials", "rigid_trucks", "articulated_trucks", "buses", "cars"]
FUEL_GROUPS = {"agriculture": "A", "manufacturing": "C", "construction": "E", "transport": "I",
               "commercial": "FGHJKLMNOPQRS"}


def road_use(kinds: pd.DataFrame, f: dict) -> pd.DataFrame:
    """Kilometres and fuel in ML a year for each row of road vehicles. Total travel by vehicle type
    is fixed; the factors only move it between industries."""
    v = kinds[kinds.type.isin(ROAD)].copy()
    far = v.kind.isin(f["transport_kinds"])
    farm = v.kind.isin(f["farm_kinds"])
    v["km"] = v.vehicles
    v.loc[far, "km"] *= v.type[far].map(f["transport_factor"]).fillna(1.0)
    v.loc[farm, "km"] *= v.type[farm].map(f["farm_factor"]).fillna(1.0)
    n = v.groupby("type").vehicles.sum() / v.groupby("type").km.sum()
    v["km"] *= v.type.map(n) * v.type.map(f["km"])
    v["ml"] = v.km * v.type.map(f["litres"]) / 100 / 1e6
    return v


def road_fuel_pj(kinds: pd.DataFrame, f: dict) -> pd.Series:
    """Road fuel by industry group."""
    v = road_use(kinds, f)
    group = {d: g for g, ds in FUEL_GROUPS.items() for d in ds}
    return v.groupby(v.division.map(group)).ml.sum() * f["gj_per_kl"] / 1000


def by_district(sites: pd.DataFrame, blocks: pd.DataFrame, home: pd.DataFrame,
                census: pd.DataFrame, share: dict, digits: int = 5) -> pd.DataFrame:
    """Modelled against registered vehicles by SA3 (digits=5) or SA4 (3), after giving both the
    same state totals, so only the pattern within each state is tested."""
    rows = []
    for t in ["light_commercials", "rigid_trucks", "articulated_trucks", "buses"]:
        m = sum(x.groupby(x.sa2_code.str[:digits])[t].sum().reindex(
            sorted({c[:digits] for c in census.index}), fill_value=0) for x in (sites, blocks, home))
        c = census[t].groupby(census.index.str[:digits]).sum() * share[t]
        d = pd.DataFrame({"model": m, "census": c})
        d = d[(d.census > 20) & (d.model > 0)]
        st = d.index.str[0]
        d["model"] *= d.census.groupby(st).transform("sum") / d.model.groupby(st).transform("sum")
        rows.append(d.assign(type=t, ratio=d.model / d.census))
    return pd.concat(rows).rename_axis("district").reset_index()


def checks(out: dict, district: pd.DataFrame, ctl: dict, cfg: dict) -> pd.DataFrame:
    """Each comparison, and whether the figure was used in the build."""
    k = out["kinds"]
    v = k.groupby(["kind", "type"]).vehicles.sum().unstack(fill_value=0)
    trucks = v.rigid_trucks + v.articulated_trucks
    hire = [x for x in cfg["fuel_check"]["transport_kinds"] if x in trucks.index]
    pj = road_fuel_pj(k, cfg["fuel_check"])
    own = ctl["own_account_road_pj"]
    abs_pj = {g: own["diesel"][g]["abs"] - own["diesel"][g]["aes"] + own["petrol"][g]["abs"]
              - own["petrol"][g]["aes"] for g in
              ("agriculture", "manufacturing", "construction", "commercial")}
    abs_pj["transport"] = ctl["transport_road_pj"]
    road = k[k.type.isin(ROAD)]
    each = road.groupby(["kind", "division", "size"]).agg(
        vehicles=("vehicles", "sum"), businesses=("businesses", "first"))
    big = each[(each.vehicles / each.businesses.where(each.businesses > 0)) > 200].vehicles.sum()
    rf = k[k.kind.eq("road_freight") & k.type.eq("rigid_trucks")].set_index("size").businesses
    rows = []
    for t, name in (("rigid_trucks", "Rigid trucks"), ("light_commercials", "Utes and vans"),
                    ("buses", "Buses"), ("articulated_trucks", "Articulated trucks")):
        r = district[district.type.eq(t)].ratio
        rows.append((f"{name}: districts within a factor of two of registrations",
                     r.between(0.5, 2).mean(), 1.0, "share", "Independent",
                     "Vehicle census, 2026, by SA3"))
    names = {"agriculture": "Farming", "manufacturing": "Manufacturing",
             "construction": "Construction", "commercial": "Retail, wholesale and services",
             "transport": "Transport"}
    for g, label in names.items():
        rows.append((f"Road fuel: {label}", pj[g], abs_pj[g], "PJ",
                     "Different basis" if g == "transport" else "Partly used",
                     "ABS Energy Account, 2023-24"))
    rows += [
        ("Road freight firms with no employees", rf["none"] / rf.sum(), 0.70, "share",
         "Different basis", "NTC, operators with one truck, 2016"),
        ("Business road vehicles, million", road.vehicles.sum() / 1e6, 3.5, "million",
         "Different basis", "Fleet association, 2020"),
        ("Vehicles in fleets of more than 200", big / road.vehicles.sum(), 0.40, "share",
         "Independent", "Fleet association, 2020"),
        ("Trucks run by transport firms", trucks[hire].sum() / trucks.sum(), 0.40, "share",
         "Used to adjust", "BITRE for 2000, quoted by the NTC"),
        ("Farm trucks", trucks["farm"], 71260, "trucks", "Used to adjust",
         "State registrations, 2013")]
    return pd.DataFrame(rows, columns=["check", "model", "comparison", "unit", "test", "source"]) \
        .assign(ratio=lambda d: d.model / d.comparison)
