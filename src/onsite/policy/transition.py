"""A yearly path to 2050 for every group of vehicles: which fuel they use, how much they burn, what
they emit and how much power they draw."""
from __future__ import annotations

import numpy as np
import pandas as pd

from onsite.decision import options
from onsite.policy.mines import tri

RANGED = ["extra", "power", "diesel_price", "ramp", "hydrogen_price", "hydrogen_extra",
          "renewable_diesel", "hurdle"]


def annuity(rate, years):
    return rate / (1 - (1 + rate) ** -years)


def ahead(path: np.ndarray, rate: np.ndarray, pay: np.ndarray, years: int) -> np.ndarray:
    """Average of a yearly price path over the years a buyer counts, discounted. path: draws x (groups
    or 1) x long enough. Gives draws x groups x years."""
    groups = rate.shape[1]
    draws = max(path.shape[0], rate.shape[0])
    out = np.zeros((draws, groups, years))
    for g in range(groups):
        n = int(pay[g])
        w = (1 + rate[:, g, None]) ** -(np.arange(n) + 1.0)
        w = w / w.sum(1, keepdims=True)
        p = path[:, min(g, path.shape[1] - 1)]
        for y in range(years):
            out[:, g, y] = (w * p[:, y:y + n]).sum(1)
    return out


def draw(n: int, rng: np.random.Generator) -> dict:
    return {k: rng.random((n, 1)) for k in RANGED}


def costs(c: pd.DataFrame, reg: dict, run: dict, policy: dict, cfg: dict,
          u: dict | None = None) -> tuple[dict, dict]:
    """Yearly cost of owning and running one vehicle, A$ thousand, by option. c: one row per group."""
    s, e = cfg["start"], cfg["end"]
    years = e - s + 1
    long = np.arange(s, e + 30)
    v, h2 = reg["vehicle_costs"]["value"], reg["hydrogen"]["value"]
    x = {k: np.array([v[m][k] for m in c.move], float) for k in (
        "price", "fall", "on_sale", "kwh", "upkeep", "saving", "charger", "turnover", "pay", "ramp")}
    kind = [v[m] for m in c.move]

    def pick(r, name):
        r = [r["low"], r["central"], r["high"]] if isinstance(r, dict) else r
        lo, mid, hi = (np.atleast_1d(np.asarray(q, float))[None] for q in r)
        return mid if u is None else tri(lo, mid, hi, u[name])
    extra = pick(np.array([k["extra"] for k in kind]).T, "extra")
    ramp = pick([x["ramp"] * f for f in (0.6, 1.0, 1.5)], "ramp")
    hurdle = reg["hurdle_rate"]["value"]
    rate = pick([[hurdle[k["buyer"]][q] for k in kind] for q in ("low", "central", "high")], "hurdle")
    pp = reg["vehicle_power_price"]["value"]
    power = np.array([pp[k["power"]] for k in kind])[None] * pick(pp["range"], "power")
    more, petrol = reg["transition_extras"]["value"], c.move.isin(cfg["petrol"]).to_numpy()
    d = pick(reg["diesel_price"]["value"], "diesel_price")
    fuel = np.where(petrol[None], d * more["petrol"] / reg["diesel_price"]["value"]["central"], d)
    credit = np.array([0.0 if k["credit"] == "none" else policy["credit"][k["credit"]] for k in kind])
    capped = c.over_cap.to_numpy(bool) if run.get("mining_credit_cap_m") else np.zeros(len(c), bool)
    cut = capped[:, None] & (long >= run.get("from", 9999))
    credits = np.where(cut, 0.0, credit[:, None])
    cp = reg["carbon_price"]["value"]
    price = np.minimum(cp["cap"], cp["start"] * (1 + cp["growth"]["central"]) ** (long - s))
    if run.get("carbon_at_cap"):
        price = np.where(long >= run["from"], cp["cap"], price)
    t = np.where(petrol, cfg["tonnes_per_kl"]["petrol"], cfg["tonnes_per_kl"]["diesel"])
    carbon = price[None] * (t * c.safeguard.to_numpy(float))[:, None] / 1000       # A$ a litre
    size = max(len(q) for q in (extra, ramp, rate, power, fuel))
    rate = np.broadcast_to(rate, (size, len(c)))
    net = fuel[..., None] - ahead((credits - carbon)[None], rate, x["pay"], years)
    kl = c.kl_each.to_numpy()[None, :, None]
    y = np.arange(years)[None, None]
    own = annuity(rate, x["pay"][None])[..., None]
    upkeep = (x["price"] * x["upkeep"])[None, :, None]
    p = x["price"][None, :, None]
    gap = extra[..., None] * (1 - x["fall"][None, :, None]) ** y
    if run.get("voucher_share"):
        truck = c.move.isin(cfg["road_trucks"]).to_numpy()[None, :, None]
        on = truck & (y + s >= run["from"])
        paid = np.where(on, gap * run["voucher_share"], 0.0) * p
        gap = np.where(on, gap * (1 - run["voucher_share"]), gap)
    else:
        paid = np.zeros((1, len(c), years))
    air = np.where(c.move.isin(cfg["underground"]), more["ventilation_per_litre"], 0.0)[None, :, None]
    spare = 1 + more["spare_battery_vehicles"]
    out = {"diesel": p * own + kl * net + upkeep,
           "battery": spare * p * (1 + gap) * own + upkeep * (1 - x["saving"][None, :, None])
           + kl * x["kwh"][None, :, None] * power[..., None] / 1000 - kl * air
           + (x["charger"] * annuity(rate, 15))[..., None]}
    gas = pick(h2["price"], "hydrogen_price")[..., None] * (1 - h2["fall"]) ** y
    fits = c.move.isin(h2["moves"]).to_numpy()
    cell = pick(h2["extra"], "hydrogen_extra")[..., None] * (1 - h2["extra_fall"]) ** y
    out["hydrogen"] = np.where(fits[None, :, None],
                               p * (1 + cell) * own + upkeep + kl * h2["kg_per_litre"] * gas - kl * air,
                               1e9)
    reach = np.clip((np.arange(s, e + 1) - s) / (cfg["suits_by"] - s), 0, 1)
    lo, hi = np.array([k["suits"] for k in kind], float).T
    suits = {"battery": (lo[:, None] + (hi - lo)[:, None] * reach)[None],
             "hydrogen": (h2["suits"] * fits)[None, :, None]}
    since = y + s - x["on_sale"][None, :, None]
    limits = {"battery": options.s_curve(since, ramp[..., None]),
              "hydrogen": options.s_curve(y + s - h2["on_sale"], h2["ramp"])}
    rd = reg["renewable_diesel"]["value"]
    dearer = pick(rd["extra"], "renewable_diesel")[..., None] * (1 - rd["fall"]) ** y
    burn = carbon[None, :, :years]
    rd_share = 1 / (1 + np.exp(np.clip((dearer - burn) / (rd["spread"] * fuel[..., None]), -60, 60)))
    rd_share = np.where(petrol[None, :, None], 0.0, rd_share)
    if m := run.get("mandate"):
        blend = m["share"] * np.clip((np.arange(s, e + 1) - m["from"] + 1)
                                     / (m["to"] - m["from"] + 1), 0, 1)
        rd_share = np.maximum(rd_share, np.where(petrol[:, None], 0.0, blend)[None])
    return out, {"suits": suits, "limits": limits, "renewable": rd_share, "kwh": x["kwh"],
                 "turnover": x["turnover"], "tonnes": t, "kg": h2["kg_per_litre"], "voucher_k": paid,
                 "dearer": dearer}


def simulate(c: pd.DataFrame, size: np.ndarray, reg: dict, run: dict, policy: dict, cfg: dict,
             u: dict | None = None) -> dict:
    """c needs move, vehicles, ml (fuel today), over_cap, safeguard, kl_each. size: groups x years."""
    cost, z = costs(c, reg, run, policy, cfg, u)
    v = reg["vehicle_costs"]["value"]
    now = np.array([v[m]["now"] for m in c.move])
    rule = reg["transition_extras"]["value"]["bus_purchase_rule"]
    floor = np.where(c.move.eq("buses").to_numpy()[:, None],
                     np.interp(np.arange(cfg["start"], cfg["end"] + 1), list(rule), list(rule.values())),
                     0.0)[None]
    shares = options.split(cost, z["suits"], z["limits"], reg["choice"]["value"]["spread"], floor)
    shape = np.broadcast_shapes(*(q.shape for q in shares.values()))
    shares = {k: np.broadcast_to(q, shape) for k, q in shares.items()}
    out = options.roll(now, z["turnover"], size, shares)
    per = (c.ml / np.maximum(1 - now, 1e-9)).to_numpy()[None, :, None]        # ML if none were electric
    liquid = out["diesel"] * per
    out["renewable_ml"] = liquid * z["renewable"]
    out["fossil_ml"] = liquid - out["renewable_ml"]
    out["power_gwh"] = out["battery"] * per * z["kwh"][None, :, None]
    out["hydrogen_kt"] = out["hydrogen"] * per * z["kg"]
    out["emissions_kt"] = out["fossil_ml"] * z["tonnes"][None, :, None]
    out["voucher_m"] = out["bought"] * shares["battery"] * z["voucher_k"] \
        * c.vehicles.to_numpy()[None, :, None] / 1000
    out["clean_fuel_m"] = out["renewable_ml"] * z["dearer"]
    return out | {"cost": cost, "sales": shares}


def site_groups(master: pd.DataFrame, classes: pd.DataFrame, road_sites: set, cfg: dict,
                mines: dict, over: set) -> pd.DataFrame:
    """Fuel at each named site by kind of work. Fuel with no vehicle type (generators, pumps, ships) is
    kept as "fixed" and never switches here."""
    from onsite.outputs.archetypes import SURFACE, UNDERGROUND, YARD
    from onsite.policy.mines import owner
    kind = classes.set_index("site_id").site_class
    haul = cfg["truck_share_surface"]["central"]
    dig = {"pit_haul": haul, "mine_support": 1 - haul}
    ug = {"ug_haul": cfg["haul_share_underground"], "ug_crew": cfg["crew_share_underground"]}
    ug["fixed"] = 1 - sum(ug.values())
    rows = []
    for r in master.itertuples():
        c = kind.get(r.site_id, r.mine_type if r.mine_type == "open_cut" else None)
        ml = 0.0 if np.isnan(r.diesel_ml) else r.diesel_ml
        rail = 0.0 if np.isnan(r.road_rail_ml) else r.road_rail_ml
        if c == "open_cut":
            part = {"large_haul": haul, "mine_support": 1 - haul}
        elif c in SURFACE:
            part = dig
        elif c in UNDERGROUND:
            part = ug
        elif c == "mixed":
            part = {k: v / 2 for k, v in {**dig, **ug}.items()}
        elif c in YARD:
            part = {"yard_handling": 1.0}
        else:
            part = {"fixed": 1.0}
        got = {k: v * ml for k, v in part.items()}
        code = str(r.anzsic).lstrip("0")
        if code[:2] == "47":
            got["trains"] = rail
        elif r.site_id in road_sites:
            got["long_freight"] = rail
        who = owner(r.responsible_emitter if isinstance(r.responsible_emitter, str) else "", mines)
        main = max(who, key=who.get)
        mine = code[:1] in ("6", "7", "8") or "trains" in got
        rows += [{"site_id": r.site_id, "move": k, "ml": v, "over_cap": bool(mine and main in over),
                  "safeguard": "Safeguard" in str(r.source_list)} for k, v in got.items() if v > 0]
    return pd.DataFrame(rows)


def groups(sites: pd.DataFrame, moves: pd.DataFrame, reg: dict, haul_kl: float) -> pd.DataFrame:
    """One row per kind of work, by whether the owner is above the credit cap and whether the site pays
    for carbon. Business vehicles away from named sites are the last rows."""
    s = sites[~sites.move.isin(["fixed", "large_haul"])]
    g = s.groupby(["move", "over_cap", "safeguard"], as_index=False).ml.sum()
    m = moves.set_index("move")
    rest = m.fuel_ml.sub(s.groupby("move").ml.sum(), fill_value=0)
    skip = ["pit_haul", "mine_support", "ug_haul", "ug_crew", "trains"]        # all at named sites
    b = pd.DataFrame({"move": [k for k in m.index if k not in skip]})
    b["ml"], b["over_cap"], b["safeguard"] = b.move.map(rest), False, False
    out = pd.concat([g.assign(named=True), b.assign(named=False)], ignore_index=True)
    v = reg["vehicle_costs"]["value"]
    now = out.move.map(lambda k: v[k]["now"])
    kl = m.fuel_ml * 1000 / m.vehicles
    kl["pit_haul"] = haul_kl
    out["kl_each"] = out.move.map(kl) / (1 - now)
    out["vehicles"] = out.ml * 1000 / out.move.map(kl)
    return out


def growth(road: pd.DataFrame, moves: pd.Series, cfg: dict) -> np.ndarray:
    """Work by year against 2026, one row per group."""
    years = np.arange(cfg["start"], cfg["end"] + 1)
    t = road.groupby(["type", "year"]).vehicles.sum()
    rows = []
    for m in moves:
        k = cfg["growth"].get(m)
        if k is None:
            rows.append(np.ones(len(years)))
        else:
            q = t[k]
            rows.append(np.interp(years, q.index, q / q[cfg["start"]]))
    return np.array(rows)


def link(u: dict) -> dict:
    """The haul truck run shares three draws with the rest, so a high diesel price is high for all."""
    return {"Diesel price": u["diesel_price"], "Electricity price": u["power"],
            "Return buyers need": u["hurdle"]}


def national(g: pd.DataFrame, size: np.ndarray, o: dict, haul: dict, haul_ml: float, fixed_ml: float,
             renewable: np.ndarray, tonnes: float) -> pd.DataFrame:
    """Central result by kind of work and year. Work at a large mine that closes is taken as moving to
    another mine with the average mix. haul: battery share by year."""
    n = size.shape[1]
    rows = []
    for i, r in enumerate(g.itertuples()):
        rows.append(pd.DataFrame({
            "move": r.move, "step": range(n), "work": r.vehicles * size[i],
            "battery": o["battery"][0, i] * r.vehicles, "hydrogen": o["hydrogen"][0, i] * r.vehicles,
            "sales": o["sales"]["battery"][0, i] * r.vehicles, "fossil_ml": o["fossil_ml"][0, i],
            "renewable_ml": o["renewable_ml"][0, i], "power_gwh": o["power_gwh"][0, i],
            "emissions_kt": o["emissions_kt"][0, i]}))
    left = haul_ml * (1 - haul["share"])
    rows.append(pd.DataFrame({
        "move": "large_haul", "step": range(n), "work": haul["trucks"], "battery": haul["share"]
        * haul["trucks"], "hydrogen": 0.0, "sales": np.nan, "fossil_ml": left * (1 - renewable),
        "renewable_ml": left * renewable, "power_gwh": haul_ml * haul["share"] * haul["kwh"],
        "emissions_kt": left * (1 - renewable) * tonnes}))
    rows.append(pd.DataFrame({
        "move": "fixed", "step": range(n), "work": 0.0, "battery": 0.0, "hydrogen": 0.0,
        "sales": np.nan, "fossil_ml": fixed_ml * (1 - renewable), "renewable_ml": fixed_ml * renewable,
        "power_gwh": 0.0, "emissions_kt": fixed_ml * (1 - renewable) * tonnes}))
    return pd.concat(rows).groupby(["move", "step"], as_index=False).sum(min_count=1)


def by_site(s: pd.DataFrame, g: pd.DataFrame, o: dict, spread: dict, haul: dict, renewable: np.ndarray,
            tonnes: float, steps: list[int]) -> pd.DataFrame:
    """Each site takes the path of its groups. haul: by large mine, share open and battery share of
    today's fleet by year, with the 10th and 90th percentile of diesel left."""
    key = g[g.named].reset_index().set_index(["move", "over_cap", "safeguard"])["index"]
    per = g.ml.to_numpy()
    lohi = np.percentile(spread["fossil_ml"], [10, 90], axis=0) / per[None, :, None]
    named = s[~s.move.isin(["large_haul", "fixed"])]
    at = key.reindex(pd.MultiIndex.from_frame(named[["move", "over_cap", "safeguard"]])).to_numpy()
    out = []
    for y in steps:
        one = {k: o[k][0, :, y] / per for k in ("fossil_ml", "renewable_ml", "power_gwh", "hydrogen_kt")}
        t = named[["site_id", "move"]].assign(step=y)
        still = named.site_id.map(pd.Series(haul["open"][:, y], haul["sites"])).fillna(1.0).to_numpy()
        for k, v in one.items():
            t[k] = v[at] * named.ml.to_numpy() * still
        for k, q in (("low_t", 0), ("high_t", 1)):
            t[k] = lohi[q][at, y] * named.ml.to_numpy() * still * tonnes * 1000
        out.append(t)
        h = pd.DataFrame({"site_id": haul["sites"], "move": "large_haul", "step": y})
        left = haul["ml"] * haul["diesel"][:, y]
        h["fossil_ml"], h["renewable_ml"] = left * (1 - renewable[y]), left * renewable[y]
        h["power_gwh"], h["hydrogen_kt"] = haul["ml"] * haul["battery"][:, y] * haul["kwh"], 0.0
        h["low_t"], h["high_t"] = (haul["ml"] * q[:, y] * (1 - renewable[y]) * tonnes * 1000
                                   for q in (haul["low"], haul["high"]))
        out.append(h)
        f = s[s.move.eq("fixed")]
        ml = f.ml.to_numpy() * f.site_id.map(pd.Series(haul["open"][:, y], haul["sites"])) \
            .fillna(1.0).to_numpy()
        out.append(pd.DataFrame({"site_id": f.site_id, "move": "fixed", "step": y,
                                 "fossil_ml": ml * (1 - renewable[y]), "renewable_ml": ml * renewable[y],
                                 "power_gwh": 0.0, "hydrogen_kt": 0.0,
                                 "low_t": ml * (1 - renewable[y]) * tonnes * 1000,
                                 "high_t": ml * (1 - renewable[y]) * tonnes * 1000}))
    t = pd.concat(out, ignore_index=True)
    t["emissions_t"] = t.fossil_ml * tonnes * 1000
    return t


def trolley(m: pd.DataFrame, reg: dict, policy: dict, tonnes: float) -> pd.DataFrame:
    """Most a trolley line can cost, per haul truck, and still pay at each large mine."""
    t, h = reg["trolley"]["value"], reg["hurdle_rate"]["value"]["major"]["central"]
    power, fuel = reg["electricity_price"]["value"], reg["diesel_price"]["value"]["central"]
    carbon, life = reg["carbon_price"]["value"]["start"], reg["haul_truck_life"]["value"]
    litres = m.haul_ml * 1e6 / m.trucks
    mwh = m.region.map(lambda k: power[k]["central"])
    years = np.minimum(life, (m.last_year - 2028).clip(lower=0))
    worth = np.where(years > 0, 1 / annuity(h, np.maximum(years, 1)), 0.0)
    out = m[["site_id", "facility", "trucks", "region", "over_cap"]].copy()
    for name, credit in (("now", policy["credit"]["off_road"]), ("capped", 0.0)):
        c = np.where(m.over_cap, credit, policy["credit"]["off_road"])
        save = litres * t["fuel_replaced"]["central"] * (
            fuel - c + tonnes * carbon / 1000 - t["kwh_per_litre"] * mwh / 1000)
        out[f"worth_{name}_m"] = save * worth / 1e6
    return out


def scorecard(nat: pd.DataFrame, money: pd.DataFrame) -> pd.DataFrame:
    """Emissions cut and cost of each policy against current settings, 2026 to 2050, not discounted.
    money: run, public_bn (paid by government, negative if it saves), fuel_bn (paid by fuel users)."""
    total = nat.groupby("run").emissions_kt.sum() / 1000
    t = money.set_index("run").assign(cut_mt=total["current"] - total)
    then = nat[nat.year.eq(2040)].groupby("run").emissions_kt.sum() / 1000
    t["cut_2040_mt"] = then["current"] - then
    base = t.loc["current"]
    for k in ("public_bn", "fuel_bn"):
        t[k] -= base[k]
        t[k.replace("_bn", "_per_t")] = (t[k] * 1000 / t.cut_mt).where(t.cut_mt.gt(0.5))
    return t.reset_index()


# Which path a business vehicle follows, by type and industry division. "" is every other division.
FOLLOWS = {
    "rigid_trucks": {"I": "local_freight", "D": "waste", "A": "farm_trucks", "": "own_goods"},
    "articulated_trucks": {"I": "long_freight", "D": "waste", "A": "farm_trucks", "": "own_goods"},
    "buses": {"I": "buses", "": "minibuses"}, "light_commercials": {"": "utes"}, "cars": {"": "cars"},
    "forklifts": {"": "yard_handling"}, "tractors": {"": "farm_machines"},
    "construction_machines": {"": "construction"}}


def by_area(tables: list[pd.DataFrame], nat: pd.DataFrame, runs: list, years: list) -> pd.DataFrame:
    """Business vehicles by small area, type and year, with battery and hydrogen counts. Away from
    named sites. SERVO reads the truck and bus rows."""
    kinds = list(FOLLOWS)
    v = pd.concat([t[["sa2_code", "division", *kinds]] for t in tables]) \
        .groupby(["sa2_code", "division"], as_index=False).sum() \
        .melt(["sa2_code", "division"], var_name="type", value_name="vehicles_2026")
    v["move"] = [FOLLOWS[t].get(d, FOLLOWS[t][""]) for t, d in zip(v.type, v.division)]
    v = v[v.vehicles_2026.gt(0)].groupby(["sa2_code", "type", "move"], as_index=False) \
        .vehicles_2026.sum()
    n = nat[nat.run.isin(runs) & nat.year.isin(years)]
    first = nat[nat.year.eq(nat.year.min())].drop_duplicates("move").set_index("move").work
    n = n.assign(grow=n.work / n.move.map(first), b=n.battery / n.move.map(first),
                 h=n.hydrogen / n.move.map(first), gwh=n.power_gwh / n.move.map(first))
    t = v.merge(n[["run", "year", "move", "grow", "b", "h", "gwh"]], on="move")
    for new, k in (("vehicles", "grow"), ("battery", "b"), ("hydrogen", "h"), ("power_gwh", "gwh")):
        t[new] = t.vehicles_2026 * t[k]
    return t.groupby(["run", "year", "sa2_code", "type"], as_index=False)[
        ["vehicles", "battery", "hydrogen", "power_gwh"]].sum()


def cost_table(g: pd.DataFrame, cost: dict, sales: dict, reg: dict, cfg: dict) -> pd.DataFrame:
    """Battery and hydrogen cost against diesel by kind of work, and the first
    year battery is both on sale and cheaper."""
    years = np.arange(cfg["start"], cfg["end"] + 1)
    d, b, h = (cost[k][0] for k in ("diesel", "battery", "hydrogen"))
    rows = []
    for k, i in g.groupby("move", sort=False).ml.idxmax().items():
        won = years[(b[i] < d[i]) & (years >= reg["vehicle_costs"]["value"][k]["on_sale"])]
        rows.append({"move": k, "gap_2026": b[i, 0] / d[i, 0] - 1, "gap_2035": b[i, 9] / d[i, 9] - 1,
                     "cheaper_from": won.min() if len(won) else np.nan,
                     "hydrogen_gap_2035": h[i, 9] / d[i, 9] - 1 if h[i, 9] < 1e6 else np.nan,
                     "sales_2030": sales["battery"][0, i, 4], "sales_2040": sales["battery"][0, i, 14]})
    return pd.DataFrame(rows)
