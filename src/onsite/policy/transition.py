"""A yearly path to 2050 for every group of vehicles: which fuel they use, how much they burn, what
they emit and how much power they draw."""
from __future__ import annotations

import numpy as np
import pandas as pd

from onsite.decision import options
from onsite.policy.mines import tri

RANGED = ["extra", "power", "diesel_price", "ramp", "hydrogen_price", "hydrogen_extra", "hurdle",
          "swap", "hybrid", "lost", "servo", "coal"]
KEY = ["move", "over_cap", "safeguard", "kind"]
OPTIONS = ["battery", "swap", "hybrid", "hydrogen"]
ELECTRIC = ["battery", "swap"]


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
          u: dict | None = None, lasting: np.ndarray | None = None) -> tuple[dict, dict]:
    """Yearly cost of owning and running one vehicle, A$ thousand, by option. c: one row per group.
    lasting: groups x years, share of the group's work at sites that run long enough to pay back."""
    s, e = cfg["start"], cfg["end"]
    years = e - s + 1
    long = np.arange(s, e + 30)
    v, h2 = reg["vehicle_costs"]["value"], reg["hydrogen"]["value"]
    x = {k: np.array([v[m][k] for m in c.move], float) for k in (
        "price", "fall", "on_sale", "kwh", "upkeep", "saving", "charger", "turnover", "pay", "ramp")}
    kind = [v[m] for m in c.move]
    use = c.use.to_numpy(float) if "use" in c else np.ones(len(c))
    band = c.band.to_numpy() if "band" in c else np.full(len(c), "")

    def pick(r, name):
        r = [r["low"], r["central"], r["high"]] if isinstance(r, dict) else r
        lo, mid, hi = (np.atleast_1d(np.asarray(q, float))[None] for q in r)
        return mid if u is None else tri(lo, mid, hi, u[name])
    dist = reg["truck_distance"]["value"]
    by_band = np.array([dist["price"].get(b, 1.0) for b in band])
    extra = pick(np.array([k["extra"] for k in kind]).T * by_band, "extra")
    ramp = pick([x["ramp"] * f for f in (0.6, 1.0, 1.5)], "ramp")
    hurdle = reg["hurdle_rate"]["value"]
    rate = pick([[hurdle[k["buyer"]][q] for k in kind] for q in ("low", "central", "high")], "hurdle")
    pp = reg["vehicle_power_price"]["value"]
    plug_at = {"near": "depot", "far": "road"}
    power = np.array([pp[plug_at.get(b, k["power"])] for b, k in zip(band, kind)])[None] \
        * pick(pp["range"], "power")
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
    p = x["price"][None, :, None]
    upkeep = (x["price"] * x["upkeep"] * use)[None, :, None]
    gap = extra[..., None] * (1 - x["fall"][None, :, None]) ** y
    if run.get("voucher_share"):
        truck = c.move.isin(cfg["road_trucks"]).to_numpy()[None, :, None]
        on = truck & (y + s >= run["from"])
        paid = np.where(on, gap * run["voucher_share"], 0.0) * p
        gap = np.where(on, gap * (1 - run["voucher_share"]), gap)
    else:
        paid = np.zeros((1, len(c), years))
    air = np.where(c.move.isin(cfg["underground"]), more["ventilation_per_litre"], 0.0)[None, :, None]
    swap, hyb, lost = (reg[k]["value"] for k in ("battery_swap", "plug_in_hybrid", "lost_output"))
    # Revenue lost while one vehicle is switched, A$ thousand, repaid over the years a buyer counts.
    scale = 0.0 if run.get("lost") == "none" else pick(lost["range"], "lost")[..., None]
    worth = np.array([lost["moves"][m]["value"] for m in c.move])
    if run.get("lost") == "profit":
        worth = worth * lost["profit"]["other"]
    stop = {k: (worth * np.array([lost["moves"][m][k] for m in c.move]))[None, :, None] * scale
            for k in OPTIONS}
    spare = 1 + more["spare_battery_vehicles"]
    station = (x["charger"] * annuity(rate, 15))[..., None]
    drive = kl * x["kwh"][None, :, None] * power[..., None] / 1000
    keep = upkeep * (1 - x["saving"][None, :, None])
    out = {"diesel": p * own + kl * net + upkeep,
           "battery": spare * p * (1 + gap) * own + keep + drive - kl * air + station
           + stop["battery"] * own}
    never = np.full((1, len(c), years), 1e9)
    has = np.array([m in swap["moves"] for m in c.move])
    out["swap"] = np.where(
        has[None, :, None], (1 + swap["extra_vehicles"]["other"]) * p
        * (1 + gap * pick(swap["added_price"], "swap")[..., None]) * own + keep + drive * swap["power"]
        - kl * air + station * swap["station"] + stop["swap"] * own, never)
    hy = [hyb["moves"].get(m) for m in c.move]
    has_h = np.array([k is not None for k in hy])
    hz = {k: np.array([q[k] if q else 0.0 for q in hy], float) for k in ("extra", "cut", "plug", "on_sale",
                                                                         "suits")}
    trim = np.minimum(0.95, hz["cut"][None] * pick(hyb["cut_range"], "hybrid"))[..., None]
    plug = hz["plug"][None, :, None]
    out["hybrid"] = np.where(
        has_h[None, :, None], p * (1 + hz["extra"][None, :, None] * (1 - hyb["extra_fall"]) ** y) * own
        + upkeep + kl * (1 - trim) * net + drive * plug - kl * trim * air + station * hyb["charger"]
        + stop["hybrid"] * own, never)
    gas = pick(h2["price"], "hydrogen_price")[..., None] * (1 - h2["fall"]) ** y
    fits = c.move.isin(h2["moves"]).to_numpy()
    cell = pick(h2["extra"], "hydrogen_extra")[..., None] * (1 - h2["extra_fall"]) ** y
    out["hydrogen"] = np.where(fits[None, :, None],
                               p * (1 + cell) * own + upkeep + kl * h2["kg_per_litre"] * gas - kl * air
                               + stop["hydrogen"] * own, 1e9)
    now = np.arange(s, e + 1)
    reach = np.clip((now - s) / (cfg["suits_by"] - s), 0, 1)
    lasts = np.ones((len(c), years)) if lasting is None else lasting

    def path(pairs):
        lo, hi = np.array(pairs, float).T
        return (lo[:, None] + (hi - lo)[:, None] * reach) * lasts
    near = band == "near"
    # Work far from base takes its electric share from SERVO, so it is left out of the choice here.
    fixed = path([dist["suits"][dist["types"][m]] if n else k["suits"]
                  for m, n, k in zip(c.move, near, kind)])
    swaps = path([swap["moves"][m]["suits"] if h else (0, 0) for m, h in zip(c.move, has)])
    here = (band != "far")[:, None]
    alone = 0.0 if run.get("battery_only") else 1.0
    suits = {"battery": (fixed * here)[None], "swap": (swaps * here * alone)[None],
             "hybrid": np.broadcast_to(hz["suits"][:, None] * alone, fixed.shape)[None],
             "hydrogen": (h2["suits"] * fits[:, None] * lasts)[None]}
    since = y + s - x["on_sale"][None, :, None]
    sale = np.array([swap["moves"][m]["on_sale"] if h else 9999 for m, h in zip(c.move, has)], float)
    limits = {"battery": options.s_curve(since, ramp[..., None]),
              "swap": options.s_curve(y + s - sale[None, :, None], 1.3 * ramp[..., None]),
              "hybrid": options.s_curve(y + s - hz["on_sale"][None, :, None], 0.7 * ramp[..., None]),
              "hydrogen": options.s_curve(y + s - h2["on_sale"], h2["ramp"])}
    rd = reg["renewable_diesel"]["value"]
    dearer = (rd["price"] - d)[..., None] * np.ones_like(y)
    burn = carbon[None, :, :years]
    rd_share = 1 / (1 + np.exp(np.clip((dearer - burn) / (rd["spread"] * fuel[..., None]), -60, 60)))
    rd_share = np.where(petrol[None, :, None], 0.0, rd_share)
    if m := run.get("mandate"):
        blend = m["share"] * np.clip((now - m["from"] + 1) / (m["to"] - m["from"] + 1), 0, 1)
        rd_share = np.maximum(rd_share, np.where(petrol[:, None], 0.0, blend)[None])
    return out, {"suits": suits, "limits": limits, "renewable": rd_share, "kwh": x["kwh"],
                 "turnover": x["turnover"], "tonnes": t, "kg": h2["kg_per_litre"], "voucher_k": paid,
                 "dearer": dearer, "cut": trim, "plug": plug, "stop": stop}


def simulate(c: pd.DataFrame, size: np.ndarray, reg: dict, run: dict, policy: dict, cfg: dict,
             u: dict | None = None, lasting: np.ndarray | None = None, servo: dict | None = None) -> dict:
    """c needs move, vehicles, ml (fuel today), over_cap, safeguard, kl_each. size: groups x years, or
    draws x groups x years. servo: electric share of long trips by run and truck type, from SERVO."""
    cost, z = costs(c, reg, run, policy, cfg, u, lasting)
    v = reg["vehicle_costs"]["value"]
    far = (c.band.eq("far") if "band" in c else pd.Series(False, c.index)).to_numpy()
    now = np.where(far, 0.0, [v[m]["now"] for m in c.move])
    rule = reg["transition_extras"]["value"]["bus_purchase_rule"]
    floor = np.where(c.move.eq("buses").to_numpy()[:, None],
                     np.interp(np.arange(cfg["start"], cfg["end"] + 1), list(rule), list(rule.values())),
                     0.0)[None]
    shares = options.split(cost, z["suits"], z["limits"], reg["choice"]["value"]["spread"], floor)
    shape = np.broadcast_shapes(*(q.shape for q in shares.values()), (len(size) if size.ndim == 3 else 1, 1, 1))
    shares = {k: np.broadcast_to(q, shape) for k, q in shares.items()}
    out = options.roll(now, z["turnover"], size, shares)
    bought = {k: out["bought"] * shares[k] for k in OPTIONS}
    if servo is not None and far.any():
        types = reg["truck_distance"]["value"]["types"]
        for g in np.flatnonzero(far):
            lo, mid, hi = servo[run.get("servo", "current")][types[c.move.iloc[g]]]
            e = mid[None] if u is None else tri(lo[None], mid[None], hi[None], u["servo"])
            whole = sum(out[k][:, g] for k in ("diesel", *OPTIONS))
            for k in ("diesel", "swap", "hybrid", "hydrogen"):
                out[k][:, g] *= 1 - e
            out["battery"][:, g] = e * whole
    per = (c.ml / np.maximum(1 - now, 1e-9)).to_numpy()[None, :, None]        # ML if none were electric
    electric = out["battery"] + out["swap"]
    liquid = (out["diesel"] + out["hybrid"] * (1 - z["cut"])) * per
    out["electric"] = electric
    out["renewable_ml"] = liquid * z["renewable"]
    out["fossil_ml"] = liquid - out["renewable_ml"]
    out["power_gwh"] = (electric + out["hybrid"] * z["plug"]) * per * z["kwh"][None, :, None]
    out["hydrogen_kt"] = out["hydrogen"] * per * z["kg"]
    out["emissions_kt"] = out["fossil_ml"] * z["tonnes"][None, :, None]
    many = c.vehicles.to_numpy()[None, :, None] / 1000
    out["voucher_m"] = (bought["battery"] + bought["swap"]) * z["voucher_k"] * many
    if servo is not None:                      # SERVO counts the grants for trucks on long trips
        out["voucher_m"][:, far] = 0.0
    out["clean_fuel_m"] = out["renewable_ml"] * z["dearer"]
    # First switches only: a vehicle that replaces one of the same kind loses no output.
    out["lost_m"] = sum(np.maximum(0, np.diff(out[k], prepend=out[k][..., :1])) * z["stop"][k]
                        for k in OPTIONS) * many
    return out | {"cost": cost, "sales": shares}


def site_groups(master: pd.DataFrame, classes: pd.DataFrame, road_sites: set, cfg: dict,
                mines: dict, over: set, ends: pd.DataFrame) -> pd.DataFrame:
    """Fuel at each named site by kind of work. Fuel with no vehicle type (generators, pumps, ships) is
    kept as "fixed" and never switches here. ends: sites that will shut, from closure.table."""
    from onsite.outputs.archetypes import SURFACE, UNDERGROUND, YARD
    from onsite.policy.mines import owner
    kind = classes.set_index("site_id").site_class
    shuts = ends.set_index("site_id").kind.replace({"thermal": "coal", "metallurgical": "coal"})
    shuts = shuts.where(shuts.isin(["coal", "power"]), "mine")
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
                  "safeguard": "Safeguard" in str(r.source_list), "kind": shuts.get(r.site_id, "")} for k, v in got.items() if v > 0]
    return pd.DataFrame(rows)


def groups(sites: pd.DataFrame, moves: pd.DataFrame, reg: dict, haul_kl: float) -> pd.DataFrame:
    """One row per kind of work, by whether the owner is above the credit cap, whether the site pays for
    carbon and whether it is a coal mine, another mine or neither. Business vehicles away from named sites
    are the last rows, with road trucks split by distance."""
    s = sites[~sites.move.isin(["fixed", "large_haul"])]
    g = s.groupby(KEY, as_index=False).ml.sum()
    m = moves.set_index("move")
    rest = m.fuel_ml.sub(s.groupby("move").ml.sum(), fill_value=0)
    skip = ["pit_haul", "mine_support", "ug_haul", "ug_crew", "trains"]        # all at named sites
    b = pd.DataFrame({"move": [k for k in m.index if k not in skip]})
    b["ml"], b["over_cap"], b["safeguard"], b["kind"] = b.move.map(rest), False, False, ""
    out = pd.concat([g.assign(named=True), b.assign(named=False)], ignore_index=True)
    v = reg["vehicle_costs"]["value"]
    kl = m.fuel_ml * 1000 / m.vehicles
    kl["pit_haul"] = haul_kl
    now = out.move.map(lambda k: v[k]["now"])
    out["kl_each"] = out.move.map(kl) / (1 - now)
    out["vehicles"] = out.ml * 1000 / out.move.map(kl)
    out["band"], out["use"] = "", 1.0
    return by_distance(out, reg)


def by_distance(g: pd.DataFrame, reg: dict) -> pd.DataFrame:
    """Road trucks away from named sites, split by distance from base and by how hard they work."""
    d = reg["truck_distance"]["value"]
    rows = []
    for r in g.to_dict("records"):
        kind = d["types"].get(r["move"])
        if kind is None or r["named"]:
            rows.append(r)
            continue
        near = d["near"].get(r["move"], d["near"][kind])          # share of kilometres
        far = d["far_km"][kind]
        trucks = near / (near + (1 - near) / far)                 # share of trucks
        for band, km, n in (("near", near, trucks), ("far", 1 - near, 1 - trucks)):
            if not km:
                continue
            for use in d["use"]:
                part = use / sum(d["use"])
                each = km / n * use * len(d["use"]) / sum(d["use"])
                rows.append(r | {"band": band, "use": each, "ml": r["ml"] * km * part,
                                 "vehicles": r["vehicles"] * n / len(d["use"]),
                                 "kl_each": r["kl_each"] * each})
    out = pd.DataFrame(rows)
    # Electric trucks on the road today all work near base, so today's share is put there.
    out["tier"] = out.groupby([*KEY, "named", "band"]).cumcount()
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


def left_open(g: pd.DataFrame, sites: pd.DataFrame, ends: pd.DataFrame, last: np.ndarray,
              cfg: dict) -> tuple[np.ndarray, np.ndarray]:
    """For each group, the share of its work still running (draws x groups x years, coal and power only,
    because other mines are replaced) and the share at sites with seven or more years to run."""
    years = np.arange(cfg["start"], cfg["end"] + 1)
    size = np.ones((len(last), len(g), len(years)))
    lasting = np.ones((len(g), len(years)))
    at = ends.set_index("site_id").index
    for i, r in enumerate(g.itertuples()):
        if not r.named or r.kind == "":
            continue
        s = sites[(sites[KEY] == [r.move, r.over_cap, r.safeguard, r.kind]).all(axis=1)]
        w, k = s.ml.to_numpy() / s.ml.sum(), at.get_indexer(s.site_id)
        on = (last[:, k, None] >= years) * w[None, :, None]
        long = (last[:, k, None] >= years + 6) * w[None, :, None]
        lasting[i] = long.sum((0, 1)) / np.maximum(on.sum((0, 1)), 1e-9)
        if r.kind in ("coal", "power"):
            size[:, i] = on.sum(1)
    return size, lasting


def servo_shares(classes: pd.DataFrame, totals: pd.DataFrame, cfg: dict) -> dict:
    """Electric share of long truck trips from SERVO, by run and truck type: low, central, high. SERVO
    has four classes. Their weights are fitted to its own total across all its scenarios."""
    from scipy.optimize import nnls
    years = np.arange(cfg["start"], cfg["end"] + 1)
    t = classes.pivot_table(index=["scenario", "year"], columns="cls", values="electric_share_vkm")
    y = totals.set_index(["scenario", "year"]).electric_share_vkm.reindex(t.index)
    w = pd.Series(nnls(t.to_numpy(), y.to_numpy())[0], t.columns)
    big = ["semi", "b_double", "road_train"]
    out = {}
    for run, names in cfg["servo"].items():
        out[run] = {}
        for kind in ("rigid", "articulated"):
            q = []
            for n in names:
                c = t.loc[n].reindex(years).ffill().bfill()
                q.append((c.rigid if kind == "rigid" else (c[big] * w[big]).sum(axis=1) / w[big].sum())
                         .to_numpy())
            out[run][kind] = np.sort(np.array(q), 0)
    return out


def link(u: dict) -> dict:
    """The haul truck run shares its draws with the rest, so a high diesel price is high for all."""
    return {"Diesel price": u["diesel_price"], "Electricity price": u["power"],
            "Return buyers need": u["hurdle"], "Output lost while switching": u["lost"],
            "Added cost of battery swap": u["swap"], "Fuel a hybrid saves": u["hybrid"]}


def national(g: pd.DataFrame, size: np.ndarray, o: dict, haul: dict, fixed_ml: np.ndarray,
             renewable: np.ndarray, tonnes: float) -> pd.DataFrame:
    """Central result by kind of work and year. Work at a mine that closes moves to another mine with the
    average mix, except coal, which ends. haul: large mine totals by year. fixed_ml: by year."""
    n = o["battery"].shape[-1]
    work = (size if size.ndim == 3 else size[None]).mean(0)
    rows = []
    for i, r in enumerate(g.itertuples()):
        rows.append(pd.DataFrame({
            "move": r.move, "band": r.band, "step": range(n), "work": r.vehicles * work[i],
            **{k: o[k].mean(0)[i] * r.vehicles for k in ("electric", *OPTIONS)},
            **{k: o[k].mean(0)[i] for k in ("fossil_ml", "renewable_ml", "power_gwh", "emissions_kt",
                                            "lost_m")}}))
    for name, h in (("large_haul", haul), ("fixed", {"liquid": fixed_ml})):
        left = h["liquid"]
        rows.append(pd.DataFrame({
            "move": name, "band": "", "step": range(n), "work": h.get("work", 0.0),
            **{k: h.get(k, 0.0) for k in ("electric", *OPTIONS, "power_gwh", "lost_m")},
            "fossil_ml": left * (1 - renewable), "renewable_ml": left * renewable,
            "emissions_kt": left * (1 - renewable) * tonnes}))
    return pd.concat(rows).groupby(["move", "band", "step"], as_index=False).sum()


def haul_total(h: dict, coal: np.ndarray, trucks: np.ndarray) -> dict:
    """Haulage at every large mine by draw and year. Work at mines other than coal that close is taken up
    by others with the same mix."""
    out = {}
    for name, k in (("liquid", "diesel_ml"), ("work", "work"), ("power_gwh", "power_gwh"),
                    ("lost_m", "lost_m"), *((q, q) for q in ("electric", *OPTIONS))):
        v = h[k]
        rest = ~coal
        still = h["work"][:, rest].sum(1)
        back = trucks[:, rest].sum(1)[:, None] / np.maximum(still, 1e-9)
        out[name] = v[:, coal].sum(1) + v[:, rest].sum(1) * back
    return out


def by_site(s: pd.DataFrame, g: pd.DataFrame, size: np.ndarray, o: dict, spread: dict, size_r: np.ndarray,
            open_: pd.DataFrame, haul: dict, renewable: np.ndarray, tonnes: float,
            steps: list[int]) -> pd.DataFrame:
    """Each site takes the path of its groups, times the chance that it is still open. haul: by large mine,
    share of today's fuel still burnt and power drawn, by year."""
    key = g[g.named].reset_index().set_index(KEY)["index"]
    per = g.ml.to_numpy()
    mean = (size if size.ndim == 3 else size[None]).mean(0)
    unit = np.maximum(mean, 1e-9) * per[:, None]                  # today's fuel for the work still running
    ends_ = np.percentile(spread["fossil_ml"] / np.maximum(size_r, 1e-9), [10, 90], axis=0) \
        / per[None, :, None]
    named = s[~s.move.isin(["large_haul", "fixed"])]
    at = key.reindex(pd.MultiIndex.from_frame(named[KEY])).to_numpy()
    f = s[s.move.eq("fixed")]
    everyone = np.ones(mean.shape[1])

    def chance(ids, y):
        return ids.map(open_.iloc[:, y]).fillna(everyone[y]).to_numpy(float)
    out = []
    for y in steps:
        still, ml = chance(named.site_id, y), named.ml.to_numpy()
        t = named[["site_id", "move"]].assign(step=y)
        for k in ("fossil_ml", "renewable_ml", "power_gwh", "hydrogen_kt"):
            t[k] = (o[k].mean(0)[:, y] / unit[:, y])[at] * ml * still
        t["lost_m"] = o["lost_m"].mean(0)[:, y][at] * ml / per[at]
        # A site more likely than one in ten to be shut has a low end of nothing.
        t["low_t"] = np.where(still < 0.9, 0.0, ends_[0][at, y]) * ml * tonnes * 1000
        t["high_t"] = np.where(still <= 0.1, 0.0, ends_[1][at, y]) * ml * tonnes * 1000
        out.append(t)
        h = pd.DataFrame({"site_id": haul["sites"], "move": "large_haul", "step": y})
        left = haul["liquid"][:, y]
        h["fossil_ml"], h["renewable_ml"] = left * (1 - renewable[y]), left * renewable[y]
        h["power_gwh"], h["hydrogen_kt"] = haul["power_gwh"][:, y], 0.0
        h["lost_m"] = haul["lost_m"][:, y]
        h["low_t"], h["high_t"] = (haul["ml"] * q[:, y] * (1 - renewable[y]) * tonnes * 1000
                                   for q in (haul["low"], haul["high"]))
        out.append(h)
        still, ml = chance(f.site_id, y), f.ml.to_numpy()
        burnt = ml * (1 - renewable[y])
        out.append(pd.DataFrame({
            "site_id": f.site_id, "move": "fixed", "step": y, "fossil_ml": burnt * still,
            "renewable_ml": ml * still * renewable[y], "power_gwh": 0.0, "hydrogen_kt": 0.0, "lost_m": 0.0,
            "low_t": burnt * (still >= 0.9) * tonnes * 1000,
            "high_t": burnt * (still > 0.1) * tonnes * 1000}))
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
    years = np.minimum(life, (m.last_year - 2028).clip(lower=0))      # last_year is the middle draw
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
    cols = {"work": "vehicles", "electric": "electric", "swap": "battery_swap", "hybrid": "hybrid",
            "hydrogen": "hydrogen", "power_gwh": "power_gwh"}
    n = nat[nat.run.isin(runs) & nat.year.isin(years)] \
        .groupby(["run", "year", "move"], as_index=False)[list(cols)].sum()
    first = nat[nat.year.eq(nat.year.min()) & nat.run.eq(runs[0])].groupby("move").work.sum()
    n[list(cols)] = n[list(cols)].div(n.move.map(first), axis=0)
    t = v.merge(n, on="move")
    t[list(cols)] = t[list(cols)].mul(t.vehicles_2026, axis=0)
    return t.groupby(["run", "year", "sa2_code", "type"], as_index=False)[list(cols)].sum() \
        .rename(columns=cols)


def cost_table(g: pd.DataFrame, cost: dict, sales: dict, z: dict, reg: dict, cfg: dict) -> pd.DataFrame:
    """Yearly cost of each option against diesel by kind of work and distance, the cheapest option in 2035,
    and the first year any battery option is on sale and cheaper. Middle users stand for each band."""
    years = np.arange(cfg["start"], cfg["end"] + 1)
    k35, k45 = 2035 - cfg["start"], 2045 - cfg["start"]
    pickd = g[g.use.eq(1.0) | g.tier.eq(1)]
    rows = []
    for (move, band), i in pickd.groupby(["move", "band"], sort=False).ml.idxmax().items():
        d = cost["diesel"][0, i]
        gap = {k: cost[k][0, i] / d - 1 for k in OPTIONS}
        there = {k: z["limits"][k][0, i if z["limits"][k].shape[1] > 1 else 0] > 0 for k in OPTIONS}
        top = g.index[g.move.eq(move) & g.band.eq(band) & g.tier.eq(2) & ~g.named]
        first = {q: years[np.any([(cost[k][0, q] < cost["diesel"][0, q]) & there[k] for k in ELECTRIC], 0)]
                 for q in (i, *top)}
        live = {"diesel": 0.0} | {k: gap[k][k35] for k in OPTIONS if gap[k][k35] < 1e3 and there[k][k35]}
        own = cost["diesel"][0, i, k35]
        life = int(reg["vehicle_costs"]["value"][move]["pay"])
        rate = reg["hurdle_rate"]["value"][reg["vehicle_costs"]["value"][move]["buyer"]]["central"]
        rows.append({"move": move, "band": band,
                     **{f"{k}_2035": gap[k][k35] if gap[k][k35] < 1e3 else np.nan for k in OPTIONS},
                     "battery_2045": gap["battery"][k45], "cheapest_2035": min(live, key=live.get),
                     "cheaper_from": first[i].min() if len(first[i]) else np.nan,
                     "cheaper_from_hard": (first[top[0]].min() if len(first[top[0]]) else 9999)
                     if band and len(top) else np.nan,
                     "lost_share": float(z["stop"]["battery"][0, i, 0]) * annuity(rate, life) / own,
                     **{f"sales_{k}_2040": sales[k][0, i, 2040 - cfg["start"]] for k in OPTIONS}})
    return pd.DataFrame(rows)
