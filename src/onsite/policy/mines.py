"""The decision step on every large open-cut mine: who owns it, how long it has left, when its trucks
fall due, and which missing facts would narrow the answer most."""
from __future__ import annotations

import warnings
from pathlib import Path

import numpy as np
import pandas as pd

from onsite.decision import site as whole
from onsite.energy.fingerprint import OFFROAD
from onsite.policy import fuel as clean_price
from onsite.policy import settings

# Drawn inputs: label, assumption, key. The rest are drawn mine by mine.
SHARED = {
    "Diesel truck price": ("haul_truck_price_diesel", None, "diesel_truck"),
    "Battery truck price": ("haul_truck_price_battery", None, "battery_truck"),
    "Fall in battery truck price": ("haul_truck_price_battery_fall", None, "fall"),
    "Electricity per litre replaced": ("haul_kwh_per_litre", None, "kwh_per_litre"),
    "Battery wear": ("haul_battery_wear", None, "wear"),
    "Maintenance saving": ("haul_maintenance", "saving", "saving"),
    "Charging equipment": ("haul_charging", None, "charger"),
    "Extra trucks for charging time": ("haul_extra_trucks", None, "extra"),
    "Diesel price": ("diesel_price", None, "diesel_price"),
    "Year battery trucks are on sale": ("battery_truck_available", None, "available"),
    "Growth in carbon price": ("carbon_price", "growth", "growth"),
    "Years to full rollout": ("choice", "rollout_years", "rollout_years"),
    "Output lost while converting": ("lost_output", "range", "lost_range"),
    "Shared site works": ("site_conversion", "works", "works_range"),
    "Added cost of battery swap": ("battery_swap", "added_price", "swap_price"),
    "Hybrid kit price": ("plug_in_hybrid", "kit", "kit"),
    "Fuel a hybrid saves": ("plug_in_hybrid", "cut_range", "cut_range"),
}
LONG = 60           # years of cost looked at
OWN = ["Electricity price", "Return buyers need", "Haul trucks' share of mine diesel",
       "Trucks at each mine", "Mine life", "Truck ages"]
INPUTS = [*SHARED, *OWN]
# Differences between owners that no fact would settle: place in the supply queue, and leaning to electric
# trucks or to hybrids.
HIDDEN = ["queue", "taste", "hybrid taste"]


def tri(low, mid, high, u):
    """Triangle draw on arrays. A range of no width gives the middle."""
    width = np.maximum(high - low, 1e-12)
    cut = (mid - low) / width
    return np.where(u < cut, low + np.sqrt(np.maximum(0, u * width * (mid - low))),
                    high - np.sqrt(np.maximum(0, (1 - u) * width * (high - mid))))


def owner(emitter: str, cfg: dict) -> dict[str, float]:
    """Parent groups behind a named company, with shares."""
    name = (emitter or "").upper()
    for words, shares in cfg["split"].items():
        if words in name:
            return shares
    for group, words in cfg["groups"].items():
        if any(w in name for w in words):
            return {group: 1.0}
    return {emitter.title() if emitter else "Not stated": 1.0}


def group_table(master: pd.DataFrame, cfg: dict, credit: float, cap: float) -> pd.DataFrame:
    """Diesel and credits by parent group, over mines and their railways."""
    code = master.anzsic.astype(str)
    m = master[code.str.match(r"^(6|60\d?|7|70\d?|8|80\d?)$")
               | master.facility.isin(["Rail", "PRL03 Rail - IOR Facility", "Pilbara Rail Operations"])]
    rows = [{"group": g, "ml": s * (r.offroad + r.rail)} for r in m.assign(
        offroad=m.diesel_ml.fillna(0), rail=m.road_rail_ml.fillna(0)).itertuples()
        for g, s in owner(r.responsible_emitter if isinstance(r.responsible_emitter, str) else "",
                          cfg).items()]
    t = pd.DataFrame(rows).groupby("group", as_index=False).ml.sum()
    t = t[t.group.ne("Not stated")].sort_values("ml", ascending=False)
    t["credits_m"] = t.ml * credit
    t["over_cap"] = t.credits_m.gt(cap)
    return t


def mineral(row, cfg: dict) -> str:
    if str(row.anzsic).startswith("6"):
        return "coal"
    for k, words in cfg["mineral"].items():
        if any(w in row.facility for w in words):
            return k
    return "iron"


def power_region(row, cfg: dict) -> str:
    for region, names in cfg["power"].items():
        if row.facility in names:
            return region
    if row.state != "WA":
        return "bowen_basin"
    return "pilbara" if row.latitude > cfg["pilbara_south_edge"] else "goldfields"


def load(proc: Path, cfg: dict, credit: float, cap: float, ends: pd.DataFrame,
         fixed: pd.Series | None = None,
         size: pd.Series | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """One row per mine with a haul truck count, and the owner table. ends: from closure.table. fixed: share of a
    site's diesel that generators burn. It is taken off diesel_ml, so what is left is for machines. size: average
    truck payload in tonnes, by site_id, where known; prices follow it."""
    master = pd.read_csv(proc / "site_master_2024-25.csv")
    f = pd.read_csv(proc / "site_fleet_2024-25.csv")
    f = f[f.type.eq("haul_trucks")][["site_id", "low", "central", "high", "evidence_level"]]
    m = f.merge(master, on="site_id").sort_values("diesel_ml", ascending=False, ignore_index=True)
    named = [*cfg["known_due"], *cfg["contractor_run"],
             *(n for v in cfg["power"].values() for n in v)]
    if lost := set(named) - set(m.facility):
        raise ValueError(f"mines.yaml names not in the mine list: {lost}")
    if fixed is not None:
        m["diesel_ml"] *= 1 - m.site_id.map(fixed).fillna(0.0)
    known = m.site_id.map(size) if size is not None else pd.Series(np.nan, m.index)
    m["truck_scale"] = (known / cfg["price_payload_t"]).fillna(1.0)
    groups = group_table(master, cfg, credit, cap)
    over = set(groups.group[groups.over_cap])
    shares = [owner(e, cfg) for e in m.responsible_emitter]
    m["group"] = [max(s, key=s.get) for s in shares]
    m["owners"] = [" and ".join(s) for s in shares]
    m["over_cap"] = m.group.isin(over)
    m["mineral"] = [mineral(r, cfg) for r in m.itertuples()]
    m["region"] = [power_region(r, cfg) for r in m.itertuples()]
    m["buyer"] = np.where(m.facility.isin(cfg["contractor_run"]), "contractor", "major")
    e = ends.set_index("site_id").reindex(m.site_id)
    m["life_known"], m["coal"] = e.known.to_numpy(bool), e.kind.to_numpy()
    for k in ("low", "mid", "high"):
        m[f"life_{k}"] = e[k].to_numpy(float)
    return m, groups


def due_dates(blocks: list[dict], trucks: float) -> dict[int, float]:
    """Trucks falling due by year. "rest" is whatever the other blocks leave."""
    given = sum(b["trucks"] for b in blocks if b["trucks"] != "rest")
    out: dict[int, float] = {}
    for b in blocks:
        n = max(0.0, trucks - given) if b["trucks"] == "rest" else min(b["trucks"], trucks)
        years = range(b["from"], b["to"] + 1)
        for y in years:
            out[y] = out.get(y, 0.0) + n / len(years)
    return out


def due_share(m: pd.DataFrame, cfg: dict) -> np.ndarray:
    """Share of each fleet falling due by year, mines x years from the start, central case."""
    n = cfg["end"] - cfg["start"] + 1
    out = np.zeros((len(m), n))
    for i, r in enumerate(m.itertuples()):
        blocks = cfg["known_due"].get(r.facility, [{"trucks": "rest", **cfg["due"]}])
        if "share" in blocks[0]:
            blocks = [{**b, "trucks": b["share"] * r.central} for b in blocks]
        for y, k in due_dates(blocks, r.central).items():
            out[i, y - cfg["start"]] = k / r.central
    return out


def sample(m: pd.DataFrame, register: dict, share: dict, cfg: dict, n: int,
           rng: np.random.Generator, lives=None) -> dict[str, np.ndarray]:
    """Random numbers behind each input. Kept apart by input, so one can be held while others move.
    lives(n, rng) gives the last year of each mine directly, so that coal closures add up to demand."""
    k = len(m)
    out = {name: rng.random((n, 1)) for name in INPUTS if name not in OWN[3:]}
    out |= {name: rng.random((n, k)) for name in [*OWN[3:], *HIDDEN]}
    return out | ({"Mine life": lives(n, rng)} if lives else {})


def settle(m: pd.DataFrame, u: dict | None, register: dict, share: dict, cfg: dict,
           a: dict, last: np.ndarray | None = None) -> dict:
    """Turn random numbers into inputs. With u=None, every input takes its central value. last: last year
    of each mine, draws x mines, from sites/closure.py. Without it, the lives in m are used."""
    k = len(m)

    def value(v, name):
        if u is None:
            return np.full((1, 1), float(v["central"]))
        return tri(v["low"], v["central"], v["high"], u[name])
    hyb = register["plug_in_hybrid"]["value"]
    x = {short: value(hyb["large_haul"]["kit"] if key == "kit" else register[a_]["value"] if key is None
                      else register[a_]["value"][key], name)
         for name, (a_, key, short) in SHARED.items()}
    x["available"] = np.round(x["available"])
    if "truck_scale" in m:                          # trucks, kits and chargers cost in line with truck size
        for q in ("diesel_truck", "battery_truck", "kit", "charger"):
            x[q] = x[q] * m.truck_scale.to_numpy()[None]

    def by_mine(table, keys, name):
        t = np.array([[table[q][e] for q in keys] for e in ("low", "central", "high")], float)
        return t[1][None] if u is None else tri(t[0][None], t[1][None], t[2][None], u[name])
    x["power"] = by_mine(register["electricity_price"]["value"], m.region, "Electricity price")
    x["rate"] = by_mine(register["hurdle_rate"]["value"], m.buyer, "Return buyers need")
    part = value(share, "Haul trucks' share of mine diesel")
    t = m[["low", "central", "high"]].to_numpy(float).T
    x["trucks"] = t[1][None] if u is None else tri(*(q[None] for q in t), u["Trucks at each mine"])
    x["haul_ml"] = m.diesel_ml.to_numpy()[None] * part
    x["litres"] = x["haul_ml"] * 1e6 / x["trucks"]
    if last is None and u is not None and u["Mine life"].max() > 1:
        last = u["Mine life"]
    if last is not None:
        x["last_year"] = last
    else:
        x["last_year"] = m.life_mid.to_numpy()[None] if u is None else np.round(
            tri(*(m[k].to_numpy()[None] for k in ("life_low", "life_mid", "life_high")), u["Mine life"]))
    lost, con = register["lost_output"]["value"], register["site_conversion"]["value"]
    x["day_value"] = m.mineral.map(lost["haul_value"]).to_numpy(float)[None]
    x["profit"] = m.mineral.map(lost["profit"]).to_numpy()[None]
    x["works"] = con["works_fixed"] + con["works_per_ml"] * m.diesel_ml.to_numpy()[None]
    x |= {"days": lost["site_days"], "swap": register["battery_swap"]["value"], "con": con,
          "hybrid": hyb | hyb["large_haul"], "hydrogen": register["hydrogen"]["value"],
          "renewable": clean_price.from_register(register, cfg["start"] + np.arange(LONG))[None, None],
          "social_rate": register["social_rate"]["value"], "replaced": ~m.mineral.eq("coal").to_numpy()}
    rng, n = np.random.default_rng(17), len(x["last_year"])
    x["drawn"] = u
    for name in HIDDEN:
        x[name] = u[name] if u is not None else rng.random((n, k))
    due = due_share(m, cfg)[None]
    if u is not None:
        lo, hi, b = (cfg["due"][q] for q in ("from", "to", "batch"))
        at = np.floor(lo + u["Truck ages"] * (hi - lo + 1))
        years = np.arange(cfg["start"], cfg["end"] + 1)
        near = (np.abs(years - at[..., None]) <= 1) & (years >= lo) & (years <= hi)
        batch = near / near.sum(-1, keepdims=True)
        fixed = m.facility.isin(cfg["known_due"]).to_numpy()[None, :, None]
        due = np.where(fixed, due, (1 - b) * due + b * batch)
    d = max(v.shape[0] for v in x.values() if isinstance(v, np.ndarray))
    x["shape"] = (d, k)
    x["due"] = np.broadcast_to(due, (d, *due.shape[1:]))
    ma, c = register["haul_maintenance"]["value"], register["carbon_price"]["value"]
    x |= {"per_hour": ma["diesel_per_hour"], "litres_per_hour": ma["litres_per_hour"],
          "life": register["haul_truck_life"]["value"], "carbon_start": c["start"],
          "carbon_cap": c["cap"],
          "t_per_litre": sum(a["emission_factors"][OFFROAD].values()) * a["diesel_gj_per_kl"] / 1e6}
    return x


def prices(m: pd.DataFrame, x: dict, run: dict, policy: dict, cfg: dict, support) -> dict:
    """Everything decision/site.py needs, for one policy."""
    s = cfg["start"]
    long = np.arange(s, s + LONG)
    shape, life = x["shape"], x["life"]

    def wide(v):
        return np.broadcast_to(v, shape).astype(float)
    capped = m.over_cap.to_numpy() if run.get("mining_credit_cap_m") else np.zeros(len(m), bool)
    cap_from = np.where(capped, run.get("from", 9999), 9999)
    market = np.minimum(x["carbon_cap"], x["carbon_start"] * (1 + x["growth"]) ** (long - 2026.0))
    market = np.where(long >= (run["from"] if run.get("carbon_at_cap") else 9999), x["carbon_cap"], market)
    lit, rate = wide(x["litres"]) / 1e6, wide(x["rate"])
    credit = policy["credit"]["off_road"] * (long[None] < cap_from[:, None]) * settings.credit_kept(run, long)
    mix, diesel = settings.blend(run, long), wide(x["diesel_price"])[..., None]
    burn = lit[..., None] * (diesel - credit[None] + mix * np.maximum(0, x["renewable"] - diesel)
                             + (1 - mix) * x["t_per_litre"] * np.broadcast_to(market, (shape[0], LONG))[:, None])
    upkeep = lit * 1e6 / x["litres_per_hour"] * x["per_hour"] / 1e6
    h, w, g, con = x["hybrid"], x["swap"], x["hydrogen"], x["con"]
    kwh, power = lit * wide(x["kwh_per_litre"]), wide(x["power"]) / 1000
    cut = np.minimum(0.95, h["cut"] * wide(x["cut_range"]))
    year = np.arange(LONG, dtype=float)
    pay = rate / (1 - (1 + rate) ** -life)
    truck, charger = wide(x["diesel_truck"]), wide(x["charger"])
    kit = wide(x["kit"])[..., None] * (1 - h["extra_fall"]) ** np.arange(LONG)
    small = charger * h["charger"] * rate / (1 - (1 + rate) ** -con["charger_life"])
    fee = {"none": 0.0, "profit": x["profit"]}.get(run.get("lost"), 1.0) * run.get("days_times", 1.0)
    batt = wide(x["battery_truck"])[..., None] * (1 - wide(x["fall"])[..., None]) ** year
    n1, n2 = 1 + wide(x["extra"]), 1 + w["extra_vehicles"]["mine"]
    save, wear = 1 - wide(x["saving"]), wide(x["wear"])
    dear = truck[..., None] + (batt - truck[..., None]) * wide(x["swap_price"])[..., None]
    cell = truck[..., None] * (1 + g["extra"]["central"] * (1 - g["extra_fall"]) ** year)
    gas = g["price"]["central"] * (1 - g["fall"]) ** 15     # at the middle of the period
    full = wide(run.get("rollout_years", x["rollout_years"]))
    sale = wide(x["available"])
    first = np.stack([whole.queue(sale, full, x["queue"]), whole.queue(sale + w["large_haul"]["later"], full, x["queue"]),
                      whole.queue(np.full(shape, float(g["on_sale"] + con["hydrogen_later"])), np.full(shape, float(g["ramp"])), x["queue"])], -1)
    if run.get("battery_only"):
        first[..., 1] = 9999
    first = np.clip(np.ceil(first) - s, 0, 9999).astype(np.int64)
    hyb_from = whole.queue(np.full(shape, float(h["on_sale"])), np.full(shape, float(h["ramp"])), 1 - x["queue"])
    hyb_from = np.full(shape, 9999) if run.get("battery_only") else np.ceil(hyb_from) - s

    def logit(u):
        u = np.clip(u, 1e-6, 1 - 1e-6)
        return np.log(u / (1 - u))
    plan, share = np.full(len(m), -1), np.ones(len(m))
    for q, p in ({} if run.get("no_plan") else cfg["announced"]).items():
        own = m.group.eq(q).to_numpy()
        if own.any():
            plan[own] = p["years"][0] - s
            share[own] = min(1.0, p["trucks"] / m.central[own].sum())
    window = np.where(plan >= 0, con["plan_window"], con["window"])
    if run.get("year"):                          # what if every mine converted in this year
        plan, share, window = np.full(len(m), run["year"] - s), np.ones(len(m)), np.full(len(m), con["window"])
    return {"trucks": wide(x["trucks"]), "due": np.ascontiguousarray(x["due"]).astype(float),
            "last": wide(x["last_year"]) - s, "earliest": first, "taste": logit(x["taste"]),
            "like_h": logit(x["hybrid taste"]) * 2, "rate": rate,
            "r_d": burn + upkeep[..., None], "r_h": burn * (1 - cut)[..., None] + (
                upkeep + h["plug"] * kwh * (power + wear) + small)[..., None],
            "a_d": truck * pay, "a_h": (truck[..., None] + kit) * pay[..., None],
            "hybrid_from": np.asarray(hyb_from, float).astype(np.int64),
            "e_run": np.stack([kwh * (power + wear) + n1 * upkeep * save,
                               kwh * (power * w["power"] + wear) + n2 * upkeep * save,
                               upkeep + lit * g["kg_per_litre"] * gas], -1),
            "e_price": np.stack([n1[..., None] * batt, n2 * dear, cell], 2) * pay[..., None, None],
            "e_charger": np.stack([n1 * charger, n2 * charger * w["station"], con["hydrogen_station"] * charger], -1),
            "works": wide(x["works_range"] * x["works"]) * (1 - run.get("works_paid", 0.0)),
            "day": wide(x["lost_range"] * x["day_value"] * fee) / 1000,
            "days": np.array([x["days"][k] for k in whole.OPTIONS], float),
            "support": support(run, x["drawn"]) if support else np.zeros((1, len(m), LONG)),
            "forced": plan, "plan_share": share, "window": window.astype(float), "cut": cut,
            "lit": lit, "kwh": wide(x["kwh_per_litre"]), "upkeep": upkeep, "diesel_net": diesel[..., 0]
            - policy["credit"]["off_road"], "hybrid_run": upkeep + h["plug"] * kwh * (power + wear) + small}


def simulate(m: pd.DataFrame, x: dict, run: dict, policy: dict, cfg: dict,
             support=None) -> dict:
    """One policy on every mine and draw. The whole site converts or it does not. support(run, draws) gives
    the yearly saving on support machines once a site has converted, A$ million (transition.plug_in)."""
    z, con = prices(m, x, run, policy, cfg, support), x["con"]
    names = ("trucks", "due", "last", "earliest", "taste", "like_h", "rate", "r_d", "r_h", "a_d", "a_h",
             "hybrid_from", "e_run", "e_price", "e_charger", "works", "day", "days", "support", "forced",
             "plan_share", "window")
    show = cfg["end"] - cfg["start"] + 1
    rule = run.get("mine_rule", {})
    if any(z[k].shape[-1] != LONG for k in ("r_d", "r_h", "a_h", "e_price", "support")):
        raise ValueError("every yearly input must cover the same long span")    # compiled code does not check
    start, which, best, parts, bear, stock, fresh, fresh_h, bear_year = whole.solve(
        *(z[k] for k in names), con["hold"], con["hold_cost"], con["resale"], con["spread"], x["life"],
        con["charger_life"], con["support_life"], con["new_mine"]["works"], con["new_mine"]["years"],
        con["wait"], rule.get("convert_by", cfg["start"] - 1) - cfg["start"], con["grace"],
        rule.get("new_mines", 9999) - cfg["start"], show)
    out = {k: stock[:, :, i] for i, k in enumerate(("diesel", "battery", "swap", "hydrogen", "hybrid"))}
    out["electric"] = out["battery"] + out["swap"]
    out["work"] = out["electric"] + out["diesel"] + out["hybrid"] + out["hydrogen"]
    lit, cut, plug = z["lit"][..., None], z["cut"][..., None], x["hybrid"]["plug"]
    out["burn"] = out["diesel"] + out["hybrid"] * (1 - cut)
    out["diesel_ml"] = out["burn"] * lit
    out["electric_own_ml"], out["hybrid_own_ml"] = out["electric"] * lit, out["hybrid"] * lit   # this mine only
    out["hybrid_ml"] = out["hybrid"] * cut * lit
    out["power_gwh"] = (out["electric"] + plug * out["hybrid"]) * lit * z["kwh"][..., None]
    size = z["trucks"]
    out["new_electric"], out["new_hybrid"] = fresh * size[..., None], fresh_h * size[..., None]
    left = size[..., None] * (out["work"] <= 0) - out["new_electric"] - out["new_hybrid"]
    out["new_work"] = size[..., None] * (out["work"] <= 0)
    out["new_ml"] = (left + out["new_hybrid"] * (1 - cut)) * lit
    out["new_gwh"] = (out["new_electric"] + plug * out["new_hybrid"]) * lit * z["kwh"][..., None]
    keep = x["replaced"][None, :, None]
    out["hybrid_ml"] = out["hybrid_ml"] + out["new_hybrid"] * cut * lit * keep
    out["all_diesel_ml"] = (out["work"] + out["new_work"] * keep) * lit
    out["electric_ml"] = (out["electric"] + out["new_electric"] * keep) * lit
    done = start >= 0
    years = np.arange(show)
    out["converted"] = np.where(done[..., None], np.clip((years - start[..., None] + 1) / z["window"][None, :, None],
                                                         0, 1), 0.0) * z["plan_share"][None, :, None] \
        * (out["work"] > 0)
    # Support machines are renewed onto batteries over the years after a site converts.
    since = np.where(done[..., None], years - start[..., None] + 1, 0)
    out["ready"] = (since > 0) & (out["work"] > 0)
    out["ramp"] = np.clip(since / con["support_life"], 0, 1) * (out["work"] > 0)
    d = z["days"][which] * (z["day"] * size)
    hit = np.where(done, start, 0)[..., None] == years
    out["lost_m"] = np.where(hit & done[..., None], d[..., None], 0.0)
    out["trucks"] = size
    out |= {"start": start, "best": best, "parts": parts, "bear": bear, "bear_year": bear_year,
            "which": which, "day_m": z["day"] * size}
    # Trucks due for renewal before any conversion.
    out["due"] = np.broadcast_to(z["due"][..., :show], out["work"].shape) * size[..., None] * (out["work"] > 0)
    late = cfg["start"] + years >= (np.where(m.over_cap, run.get("from", 9999), 9999) if run.get(
        "mining_credit_cap_m") else np.full(len(m), 9999))[:, None]
    out["credits_m"] = out["diesel_ml"] * policy["credit"]["off_road"] * ~late[None] \
        * settings.credit_kept(run, cfg["start"] + years)
    # Public share of site works, and the whole cost to the economy by year, A$ million. Taxes are left out.
    share = run.get("works_paid", 0.0)
    once = np.where(hit & done[..., None], (z["works"] / max(1 - share, 1e-9))[..., None], 0.0)
    out["works_paid_m"] = once * share
    out["cost_m"] = resources(out, z, x, once, cfg)
    return out


def resources(o: dict, z: dict, x: dict, works: np.ndarray, cfg: dict) -> np.ndarray:
    """Yearly cost of haulage to the economy: trucks and chargers spread over their lives, energy without
    excise, upkeep, site works and lost output. New mines are included, as diesel, hybrid or battery."""
    years, r = np.arange(o["work"].shape[-1]), x["social_rate"]

    def spread(n):
        return r / (1 - (1 + r) ** -n)
    life, con, own = x["life"], x["con"], z["rate"] / (1 - (1 + z["rate"]) ** -x["life"])
    capital = {"diesel": (z["a_d"] / own)[..., None], "hybrid": z["a_h"][..., years] / own[..., None]}
    capital |= {k: z["e_price"][:, :, i][..., years] / own[..., None] for i, k in enumerate(whole.OPTIONS)}
    lit, up = z["lit"][..., None], z["upkeep"][..., None]
    fuel = lit * z["diesel_net"][..., None]
    run = {"diesel": fuel + up, "hybrid": fuel * (1 - z["cut"][..., None]) + z["hybrid_run"][..., None]}
    run |= {k: z["e_run"][:, :, i][..., None] for i, k in enumerate(whole.OPTIONS)}
    charge = {k: z["e_charger"][:, :, i][..., None] * spread(con["charger_life"])
              for i, k in enumerate(whole.OPTIONS)}
    fresh = {"battery": o["new_electric"], "hybrid": o["new_hybrid"]}
    fresh["diesel"] = o["new_work"] - fresh["battery"] - fresh["hybrid"]
    keep = x["replaced"][None, :, None]
    total = 0.0
    for k in ("diesel", "hybrid", *whole.OPTIONS):
        n = o[k] + fresh.get(k, 0.0) * keep
        total = total + n * (capital[k] * spread(life) + run[k] + charge.get(k, 0.0))
    works = works.cumsum(-1) * (o["work"] > 0) * spread(con["new_mine"]["years"])
    return total + works + o["lost_m"]


def national(o: dict, k: str = "electric") -> np.ndarray:
    """Share of haulage at mines still open done by battery trucks, charged or swapped, draws x years."""
    return o[k].sum(1) / np.maximum(o["work"].sum(1), 1e-9)


def starts(m: pd.DataFrame, o: dict, run: dict, cfg: dict) -> pd.DataFrame:
    """When each mine converts, over the closure draws: how often, the middle year with its range, the option
    picked most and the last year of work."""
    done = o["start"] >= 0
    year = np.where(done, o["start"] + cfg["start"], np.nan)
    with np.errstate(all="ignore"), warnings.catch_warnings():
        warnings.simplefilter("ignore")
        lo, mid, hi = np.nanpercentile(year, [10, 50, 90], axis=0)
    pick = np.array([(done & (o["which"] == i)).sum(0) for i in range(len(whole.OPTIONS))])
    return pd.DataFrame({"site_id": m.site_id, "chance": done.mean(0), "year": np.round(mid), "early": np.round(lo),
                         "late": np.round(hi), "option": np.array(whole.OPTIONS)[pick.argmax(0)]})


def value_of_facts(m, register, share, policy, cfg, a, support, lives=None, year: int = 2040,
                   seed: int = 7) -> tuple[pd.DataFrame, pd.DataFrame]:
    """How much of the spread in the answer each input causes on its own (first order Sobol index).

    Two separate sets of draws are made. For each input, the second set is rerun with that one input
    taken from the first. If the answers then move together, that input drives the spread."""
    rng, i = np.random.default_rng(seed), year - cfg["start"]
    run = policy["runs"]["current"]

    def answers(u):
        o = simulate(m, settle(m, u, register, share, cfg, a), run, policy, cfg, support)
        return {"share": national(o)[:, i:i + 1], "diesel": o["diesel_ml"].sum((1, 2))[:, None],
                "site": o["burn"][..., i] / np.maximum(o["trucks"], 1e-9)}
    one, two = (sample(m, register, share, cfg, cfg["draws"], rng, lives) for _ in range(2))
    ya, yb = answers(one), answers(two)
    rows, sites = [], []
    for name in INPUTS:
        yi = answers(two | {name: one[name]})
        s = {k: index(ya[k], yi[k], yb[k]) for k in ya}
        rows.append({"input": name, "share": s["share"][0], "diesel": s["diesel"][0],
                     "site": float(np.average(s["site"], weights=m.central))})
        sites.append(pd.Series(s["site"], name=name))
    return pd.DataFrame(rows), pd.concat(sites, axis=1)


def index(a: np.ndarray, both: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Share of variance, one value per column. a and both share one input; b shares the rest."""
    mid = (a.mean(0) + both.mean(0)) / 2
    var = (a.var(0) + both.var(0)) / 2
    return np.clip(((a - mid) * (both - b)).mean(0) / np.maximum(var, 1e-12), 0, 1)


def by_year(m: pd.DataFrame, x: dict, spread: dict, runs: dict, policy: dict, cfg: dict,
            support) -> tuple[pd.DataFrame, dict]:
    """National result by year for each policy. x: central inputs, with draws of closing dates and of how
    owners differ. spread: draws of every input, for the 10th to 90th percentile and their average."""
    years, rows, runs_out = np.arange(cfg["start"], cfg["end"] + 1), [], {}
    keep = ("electric", "swap", "hybrid", "hydrogen", "work", "due", "diesel_ml", "power_gwh", "credits_m",
            "lost_m")
    for r, run in runs.items():
        o = simulate(m, x, run, policy, cfg, support)
        q = national(simulate(m, spread, run, policy, cfg, support))
        lo, hi = np.percentile(q, [10, 90], axis=0)
        t = {k: o[k].mean(0).sum(0) for k in keep}
        rows.append(pd.DataFrame({
            "run": r, "year": years, "share": t["electric"] / t["work"], "p10": lo, "p90": hi,
            "mean": q.mean(0),
            "swap": t["swap"] / t["work"], "hybrid": t["hybrid"] / t["work"], "due": t["due"],
            "mines": o["converted"].mean(0).sum(0), "diesel_ml": t["diesel_ml"], "power_gwh": t["power_gwh"],
            "credits_m": t["credits_m"], "trucks_open": t["work"], "lost_m": t["lost_m"]}))
        if r in ("current", "tax_cap"):
            runs_out[r] = {k: o[k].mean(0) for k in (*keep, "converted")}
        del o
    return pd.concat(rows, ignore_index=True), runs_out


def cases(m: pd.DataFrame, x: dict, runs: dict, policy: dict, cfg: dict, support,
          year: int) -> pd.DataFrame:
    """The business case for converting each mine in one year, in that year's value, with central inputs and
    each mine's middle closing date. Adds the most days of lost output the best year could bear."""
    rows = []
    for r in ("current", "tax_cap"):
        o = simulate(m, x, runs[r] | {"year": year}, policy, cfg, support)
        best = simulate(m, x, runs[r] | {"no_plan": True}, policy, cfg, support)
        grow = (1 + np.broadcast_to(x["rate"], x["shape"])[0]) ** (year - cfg["start"])
        t = pd.DataFrame(o["parts"][0] * grow[:, None], columns=whole.PARTS)
        t.insert(0, "run", r)
        t.insert(0, "site_id", m.site_id.to_numpy())
        t["gain"] = t[whole.PARTS].sum(axis=1)
        t["day_m"], t["days"] = o["day_m"][0], x["days"]["battery"]
        t["bear_days"] = np.maximum(0, best["bear"][0])
        t["bear_year"] = np.where(best["bear"][0] > 0, best["bear_year"][0] + cfg["start"], np.nan)
        t["open"] = np.broadcast_to(x["last_year"], x["shape"])[0] >= year
        rows.append(t)
    return pd.concat(rows, ignore_index=True)


def by_mine(m: pd.DataFrame, x: dict, runs_out: dict, facts: pd.DataFrame, case: pd.DataFrame,
            cfg: dict) -> pd.DataFrame:
    """One row per mine: closing date, value of a day's output, days it could afford to lose, and the chance
    that it has converted if it is still open."""
    at = {y: y - cfg["start"] for y in (2040, 2050)}
    out = m[["site_id", "facility", "state", "owners", "group", "mineral", "region", "over_cap",
             "central", "diesel_ml", "life_known"]].rename(columns={"central": "trucks"})
    last = np.broadcast_to(x["last_year"], x["shape"])
    out["last_year"], out["last_low"], out["last_high"] = np.round(np.percentile(last, [50, 10, 90], axis=0))
    out["haul_ml"] = np.broadcast_to(x["haul_ml"], x["shape"]).mean(0)
    c = case.set_index(["run", "site_id"])
    for r in ("current", "tax_cap"):
        o = runs_out[r]
        out[f"bear_{r}"] = c.loc[r].bear_days.reindex(m.site_id).to_numpy()
        for y in (2040, 2050):
            w = o["work"][:, at[y]]
            open_ = w / np.maximum(o["work"][:, 0], 1e-9)
            out[f"share_{r}_{y}"] = np.where(open_ > 0.02, o["electric"][:, at[y]] / np.maximum(w, 1e-9), np.nan)
            if r == "current":
                out[f"hybrid_{y}"] = np.where(open_ > 0.02, o["hybrid"][:, at[y]] / np.maximum(w, 1e-9), np.nan)
                out[f"open_{y}"] = open_
    out["day_m"] = c.loc["current"].day_m.reindex(m.site_id).to_numpy()
    out["lost_m"] = out.day_m * x["days"]["battery"]
    out["due_early"] = runs_out["current"]["due"][:, :5].sum(1)
    out["power_gwh"] = out.haul_ml * float(np.mean(x["kwh_per_litre"]))
    out["learn_first"] = facts.idxmax(axis=1).to_numpy()
    return out


def narrowed(m, register, share, policy, cfg, a, support, lives=None, year: int = 2040,
             seed: int = 11) -> pd.DataFrame:
    """Spread left once the facts that can be looked up today are known, held at their centre."""
    rng, i = np.random.default_rng(seed), year - cfg["start"]
    u = sample(m, register, share, cfg, cfg["draws"], rng, lives)
    rows, mid = [], {k: np.full_like(v, 0.5) if k != "Mine life" else np.median(v, 0, keepdims=True)
                     for k, v in u.items()}
    steps = [("Nothing more", [])] + [(k, v) for k, v in cfg["facts"].items()]
    known: list[str] = []
    for label, names in steps:
        known += names
        x = settle(m, u, register, share, cfg, a)
        if known:
            c = settle(m, mid, register, share, cfg, a)
            shorts = {n: s for n, (_, _, s) in SHARED.items()} | {
                "Electricity price": "power", "Return buyers need": "rate",
                "Trucks at each mine": "trucks", "Mine life": "last_year",
                "Haul trucks' share of mine diesel": "haul_ml"}
            for n in known:
                if n == "Truck ages":        # each mine's own batch date, taken as known
                    x["due"] = np.broadcast_to(x["due"][:1], x["due"].shape)
                else:
                    x[shorts[n]] = np.broadcast_to(c[shorts[n]][:1], x[shorts[n]].shape)
            x["litres"] = x["haul_ml"] * 1e6 / x["trucks"]
            x["drawn"] = u | {n: np.full_like(u[n], 0.5) for n in known}
        o = simulate(m, x, policy["runs"]["current"], policy, cfg, support)
        s, site = national(o)[:, i], o["burn"][..., i] / np.maximum(o["trucks"], 1e-9)
        lo, hi = np.percentile(s, [10, 90])
        slo, shi = np.percentile(site, [10, 90], axis=0)
        rows.append({"known": label, "low": lo, "high": hi, "width": hi - lo,
                     "site_width": float(np.average(shi - slo, weights=m.central))})
    return pd.DataFrame(rows)


def checks(m: pd.DataFrame, groups: pd.DataFrame, proc: Path, published: pd.DataFrame,
           cap: float) -> pd.DataFrame:
    """Published national and company figures beside the model's own."""
    master = pd.read_csv(proc / "site_master_2024-25.csv")
    code, ml = master.anzsic.astype(str), master.diesel_ml.fillna(0)
    f = pd.read_csv(proc / "site_fleet_2024-25.csv")
    o = pd.read_csv(proc / "site_vehicles_other_2024-25.csv")
    o = o[o.site_class.isin(["surface", "mixed"])]
    n = pd.concat([f, o]).groupby("type").central.sum()
    g = groups.set_index("group").ml
    ours = {
        "mining_diesel": ml[code.str.match(r"^(6|60\d?|8|80\d?)$")].sum(),
        "coal_diesel": ml[code.str.match(r"^(6|60\d?)$")].sum(),
        "groups_35": int(groups.credits_m.gt(35).sum()), "groups_50": int(groups.credits_m.gt(50).sum()),
        "top30_share": groups.ml.nlargest(30).sum() / groups.ml.sum(),
        "bhp": g["BHP"], "rio": g["Rio Tinto"], "glencore": g["Glencore"],
        "fortescue_yancoal": g["Fortescue"] + g["Yancoal"],
        "fortescue_trucks": m[m.group.eq("Fortescue")].central.sum(),
        "trucks": n["haul_trucks"] + n["water_carts"], "dozers": n["dozers"],
        "excavators": n["excavators"], "graders": n["graders"], "wheel_loaders": n["wheel_loaders"]}
    if lost := set(published.key) - set(ours):
        raise ValueError(f"mining_checks.csv keys with no model figure: {lost}")
    out = published.assign(model=published.key.map(ours))
    out["gap"] = out.model / out.published - 1
    return out
