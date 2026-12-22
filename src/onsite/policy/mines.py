"""The decision step on every large open-cut mine: who owns it, how long it has left, when its trucks
fall due, and which missing facts would narrow the answer most."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from onsite.decision import engine, fleet
from onsite.energy.fingerprint import OFFROAD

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
    "Output lost while switching": ("lost_output", "range", "lost_range"),
    "Added cost of battery swap": ("battery_swap", "added_price", "swap_price"),
    "Hybrid kit price": ("plug_in_hybrid", "kit", "kit"),
    "Fuel a hybrid saves": ("plug_in_hybrid", "cut_range", "cut_range"),
}
OPTIONS = ["battery", "swap", "hybrid", "hydrogen"]
ELECTRIC = ["battery", "swap"]
OWN = ["Electricity price", "Return buyers need", "Haul trucks' share of mine diesel",
       "Trucks at each mine", "Mine life", "Truck ages"]
INPUTS = [*SHARED, *OWN]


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


def load(proc: Path, cfg: dict, credit: float, cap: float, ends: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """One row per mine with a haul truck count, and the owner table. ends: from closure.table."""
    master = pd.read_csv(proc / "site_master_2024-25.csv")
    f = pd.read_csv(proc / "site_fleet_2024-25.csv")
    f = f[f.type.eq("haul_trucks")][["site_id", "low", "central", "high", "evidence_level"]]
    m = f.merge(master, on="site_id").sort_values("diesel_ml", ascending=False, ignore_index=True)
    named = [*cfg["known_due"], *cfg["contractor_run"],
             *(n for v in cfg["power"].values() for n in v)]
    if lost := set(named) - set(m.facility):
        raise ValueError(f"mines.yaml names not in the mine list: {lost}")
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


def due_share(m: pd.DataFrame, cfg: dict) -> np.ndarray:
    """Share of each fleet falling due by year, mines x years from the start, central case."""
    n = cfg["end"] - cfg["start"] + 1
    out = np.zeros((len(m), n))
    for i, r in enumerate(m.itertuples()):
        blocks = cfg["known_due"].get(r.facility, [{"trucks": "rest", **cfg["due"]}])
        if "share" in blocks[0]:
            blocks = [{**b, "trucks": b["share"] * r.central} for b in blocks]
        for y, k in engine.due_dates(blocks, r.central).items():
            out[i, y - cfg["start"]] = k / r.central
    return out


def sample(m: pd.DataFrame, register: dict, share: dict, cfg: dict, n: int,
           rng: np.random.Generator, lives=None) -> dict[str, np.ndarray]:
    """Random numbers behind each input. Kept apart by input, so one can be held while others move.
    lives(n, rng) gives the last year of each mine directly, so that coal closures add up to demand."""
    k = len(m)
    out = {name: rng.random((n, 1)) for name in INPUTS if name not in OWN[3:]}
    out |= {name: rng.random((n, k)) for name in OWN[3:]}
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
    lost = register["lost_output"]["value"]
    x["lost"] = x["lost_range"] * m.mineral.map(lost["haul_value"]).to_numpy()[None]
    x["profit"] = m.mineral.map(lost["profit"]).to_numpy()[None]
    x |= {"days": lost["haul_days"], "swap": register["battery_swap"]["value"],
          "hybrid": hyb | hyb["large_haul"], "hydrogen": register["hydrogen"]["value"]}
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


def simulate(m: pd.DataFrame, x: dict, run: dict, policy: dict, choice: dict, cfg: dict) -> dict:
    """One policy on every mine and draw."""
    s, e = cfg["start"], cfg["end"]
    capped = m.over_cap.to_numpy() if run.get("mining_credit_cap_m") else np.zeros(len(m), bool)
    z = x | {"credit": policy["credit"]["off_road"],
             "cap_from": np.where(capped, run.get("from", 9999), 9999),
             "carbon_from": run["from"] if run.get("carbon_at_cap") else 9999}
    z["lost"] = {"none": 0 * x["lost"], "profit": x["lost"] * x["profit"]}.get(run.get("lost"), x["lost"])
    cost = fleet.costs(z, s, e)
    trucks = np.broadcast_to(x["trucks"], x["shape"]).astype(float)
    due = x["due"] * trucks[..., None]
    if run.get("hold"):
        due = fleet.hold(due, run["hold"], s, s + 5)
    plan = np.zeros((len(m), e - s + 1))
    if not run.get("no_plan"):
        for g, p in cfg["announced"].items():
            own = m.group.eq(g).to_numpy()
            if not own.any():
                continue
            part = min(1.0, p["trucks"] / m.central[own].sum())
            for y in p["years"]:
                plan[own, y - s] = part / len(p["years"])
    last = np.broadcast_to(x["last_year"], x["shape"])
    out = fleet.run(trucks, due, last, x["available"], cost,
                    choice | {"rollout_years": run.get("rollout_years", x["rollout_years"])},
                    x["life"], s, e, plan, others(x, run), x["days"])
    out["hydrogen"] = out.get("hydrogen", np.zeros_like(out["diesel"]))
    for k in ("swap", "hybrid"):
        out[k] = out.get(k, np.zeros_like(out["diesel"]))
    out["electric"] = out["battery"] + out["swap"]
    out["work"] = out["electric"] + out["diesel"] + out["hybrid"] + out["hydrogen"]
    cut = np.minimum(0.95, x["hybrid"]["cut"] * np.broadcast_to(x["cut_range"], x["shape"])[..., None])
    burn = out["diesel"] + out["hybrid"] * (1 - cut)
    lit = np.broadcast_to(x["litres"], x["shape"])[..., None]
    out |= {"burn": burn, "diesel_ml": burn * lit / 1e6, "cost": cost,
            "charged": out["electric"] + x["hybrid"]["plug"] * out["hybrid"],
            "lost_m": out["lost_days"] * np.broadcast_to(x["lost"], x["shape"])[..., None] / 1000,
            "power_gwh": (out["electric"] + x["hybrid"]["plug"] * out["hybrid"]) * lit
            * np.broadcast_to(x["kwh_per_litre"], x["shape"])[..., None] / 1e6}
    # Credits still paid on haul truck fuel, taking a capped group's haulage as wholly above the cap.
    late = np.arange(s, e + 1) >= z["cap_from"][:, None]
    out["credits_m"] = out["diesel_ml"] * policy["credit"]["off_road"] * ~late[None]
    return out


def others(x: dict, run: dict) -> dict:
    """The options beside fixed charging: first year, years to full supply, suited work, mine life."""
    if run.get("battery_only"):
        return {}
    s, h, g = x["swap"]["large_haul"], x["hybrid"], x["hydrogen"]
    full = run.get("rollout_years", x["rollout_years"])
    return {"swap": {"from": x["available"] + s["later"], "ramp": full, "suits": s["suits"], "needs": 7},
            "hybrid": {"from": h["on_sale"], "ramp": h["ramp"], "suits": 1.0, "needs": 4},
            "hydrogen": {"from": g["on_sale"] + 5, "ramp": g["ramp"], "suits": g["suits"], "needs": 7}}


def national(o: dict, k: str = "electric") -> np.ndarray:
    """Share of haulage at mines still open done by battery trucks, charged or swapped, draws x years."""
    return o[k].sum(1) / np.maximum(o["work"].sum(1), 1e-9)


def value_of_facts(m, register, share, policy, choice, cfg, a, lives=None, year: int = 2040,
                   seed: int = 7) -> tuple[pd.DataFrame, pd.DataFrame]:
    """How much of the spread in the answer each input causes on its own (first order Sobol index).

    Two separate sets of draws are made. For each input, the second set is rerun with that one input
    taken from the first. If the answers then move together, that input drives the spread."""
    rng, i = np.random.default_rng(seed), year - cfg["start"]
    run = policy["runs"]["current"]

    def answers(u):
        o = simulate(m, settle(m, u, register, share, cfg, a), run, policy, choice, cfg)
        site = o["electric"][..., i] / np.maximum(o["work"][..., i], 1e-9)
        gap = o["cost"]["battery"][..., cfg["compare_year"] - cfg["start"]] \
            / o["cost"]["diesel"][..., cfg["compare_year"] - cfg["start"]] - 1
        return {"share": national(o)[:, i:i + 1], "diesel": o["diesel_ml"].sum((1, 2))[:, None],
                "site": site, "gap": gap}
    one, two = (sample(m, register, share, cfg, cfg["draws"], rng, lives) for _ in range(2))
    ya, yb = answers(one), answers(two)
    rows, sites = [], []
    for name in INPUTS:
        yi = answers(two | {name: one[name]})
        s = {k: index(ya[k], yi[k], yb[k]) for k in ya}
        rows.append({"input": name, "share": s["share"][0], "diesel": s["diesel"][0],
                     "site": float(np.average(s["site"], weights=m.central)),
                     "gap": float(np.average(s["gap"], weights=m.central))})
        sites.append(pd.Series(s["site"], name=name))
    return pd.DataFrame(rows), pd.concat(sites, axis=1)


def index(a: np.ndarray, both: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Share of variance, one value per column. a and both share one input; b shares the rest."""
    mid = (a.mean(0) + both.mean(0)) / 2
    var = (a.var(0) + both.var(0)) / 2
    return np.clip(((a - mid) * (both - b)).mean(0) / np.maximum(var, 1e-12), 0, 1)


def narrowed(m, register, share, policy, choice, cfg, a, lives=None, year: int = 2040,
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
        o = simulate(m, x, policy["runs"]["current"], policy, choice, cfg)
        s, site = national(o)[:, i], o["electric"][..., i] / np.maximum(o["work"][..., i], 1e-9)
        lo, hi = np.percentile(s, [10, 90])
        slo, shi = np.percentile(site, [10, 90], axis=0)
        rows.append({"known": label, "low": lo, "high": hi, "width": hi - lo,
                     "site_width": float(np.average(shi - slo, weights=m.central))})
    return pd.DataFrame(rows)


def by_year(m: pd.DataFrame, x: dict, spread: dict, runs: dict, policy: dict, choice: dict,
            cfg: dict) -> tuple[pd.DataFrame, dict]:
    """National result by year for each policy: central case and the 10th to 90th percentile."""
    years, rows, central = np.arange(cfg["start"], cfg["end"] + 1), [], {}
    for r, run in runs.items():
        o = central[r] = simulate(m, x, run, policy, choice, cfg)
        q = np.percentile(national(simulate(m, spread, run, policy, choice, cfg)), [10, 50, 90],
                          axis=0)
        t = {k: o[k].mean(0).sum(0) for k in ("electric", "swap", "hybrid", "hydrogen", "work", "due",
                                              "diesel_ml", "power_gwh", "credits_m", "lost_m")}
        rows.append(pd.DataFrame({
            "run": r, "year": years, "share": t["electric"] / t["work"], "p10": q[0], "p50": q[1],
            "p90": q[2], "swap": t["swap"] / t["work"], "hybrid": t["hybrid"] / t["work"],
            "hydrogen": t["hydrogen"] / t["work"], "due": t["due"], "diesel_ml": t["diesel_ml"],
            "power_gwh": t["power_gwh"], "credits_m": t["credits_m"], "trucks_open": t["work"],
            "lost_m": t["lost_m"]}))
    return pd.concat(rows, ignore_index=True), central


def by_mine(m: pd.DataFrame, x: dict, central: dict, facts: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """One row per mine: cost gap and battery share with and without the credit cap."""
    at = {y: y - cfg["start"] for y in (cfg["compare_year"], 2040, 2050)}
    out = m[["site_id", "facility", "state", "owners", "group", "mineral", "region", "over_cap",
             "central", "diesel_ml", "life_known"]].rename(columns={"central": "trucks"})
    last = np.broadcast_to(x["last_year"], x["shape"])
    out["last_year"], out["last_low"], out["last_high"] = np.round(np.percentile(last, [50, 10, 90], axis=0))
    out["haul_ml"] = x["haul_ml"][0]
    for r in ("current", "tax_cap"):
        o = central[r]
        c = {k: np.median(v[:, :, at[cfg["compare_year"]]], axis=0) for k, v in o["cost"].items()}
        out[f"gap_{r}"] = c["battery"] / c["diesel"] - 1
        if r == "current":
            names = ["diesel", *OPTIONS]
            c = {k: np.median(v[:, :, at[2040]], axis=0) for k, v in o["cost"].items()}
            out["cheapest"] = np.array(names)[np.argmin([c[k] for k in names], 0)]
            for k in OPTIONS:
                out[f"gap_{k}_2040"] = c[k] / c["diesel"] - 1
        for y in (2040, 2050):
            e, h, w = (o[k][..., at[y]].mean(0) for k in ("electric", "hybrid", "work"))
            open_ = w / out.trucks.to_numpy()
            out[f"share_{r}_{y}"] = np.where(open_ > 0.02, e / np.maximum(w, 1e-9), np.nan)
            if r == "current":
                out[f"hybrid_{y}"] = np.where(open_ > 0.02, h / np.maximum(w, 1e-9), np.nan)
                out[f"open_{y}"] = open_
    out["lost_m"] = central["current"]["lost_m"].mean(0).sum(1)
    out["lost_each_m"] = x["lost"][0] * x["days"]["battery"] / 1000
    sale = int(x["available"][0, 0]) - cfg["start"]
    out["due_early"] = central["current"]["due"].mean(0)[:, :sale].sum(1)
    out["power_gwh"] = x["haul_ml"][0] * float(x["kwh_per_litre"][0, 0])
    out["learn_first"] = facts.idxmax(axis=1).to_numpy()
    return out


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
