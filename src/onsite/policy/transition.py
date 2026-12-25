"""A yearly path to 2050 for every group of vehicles: which fuel they use, how much they burn, what
they emit and how much power they draw."""
from __future__ import annotations

import numpy as np
import pandas as pd

from onsite.decision import options
from onsite.policy import fuel as clean_price
from onsite.policy import settings
from onsite.policy.mines import tri

RANGED = ["extra", "power", "diesel_price", "ramp", "hydrogen_price", "hydrogen_extra", "hurdle",
          "swap", "hybrid", "lost", "servo", "coal"]
KEY = ["move", "over_cap", "safeguard", "kind", "big"]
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
    if "years" in c:                    # trucks sold on after a few years of hard work
        x["turnover"] = np.where(c.years.gt(0), c.years, x["turnover"])
    use = c.use.to_numpy(float) if "use" in c else np.ones(len(c))
    band = c.band.to_numpy() if "band" in c else np.full(len(c), "")

    def pick(r, name):
        r = [r["low"], r["central"], r["high"]] if isinstance(r, dict) else r
        lo, mid, hi = (np.atleast_1d(np.asarray(q, float))[None] for q in r)
        return mid if u is None or name not in u else tri(lo, mid, hi, u[name])
    dist = reg["truck_distance"]["value"]
    by_band = np.array([dist["price"].get(b, 1.0) for b in band])
    named = c.named.to_numpy(bool) if "named" in c else np.zeros(len(c), bool)
    extra = pick(np.array([k.get("extra_named", k["extra"]) if n else k["extra"] for k, n in zip(kind, named)]).T * by_band, "extra")
    ramp = pick([x["ramp"] * f for f in (0.6, 1.0, 1.5)], "ramp")
    hurdle = reg["hurdle_rate"]["value"]
    rate = pick([[hurdle[k["buyer"]][q] for k in kind] for q in ("low", "central", "high")], "hurdle")
    pp = reg["vehicle_power_price"]["value"]
    plug_at = {"near": "depot", "far": "road"}
    power = np.array([pp[plug_at.get(b, k["power"])] for b, k in zip(band, kind)])[None] \
        * pick(pp["range"], "power")
    # Replacement batteries are paid for by the kWh, on top of the power.
    power = power + 1000 * reg["haul_battery_wear"]["value"]["central"] * c.move.isin(
        reg["transition_extras"]["value"]["wear_moves"]).to_numpy()[None]
    more, petrol = reg["transition_extras"]["value"], c.move.isin(cfg["petrol"]).to_numpy()
    d = pick(reg["diesel_price"]["value"], "diesel_price")
    fuel = np.where(petrol[None], d * more["petrol"] / reg["diesel_price"]["value"]["central"], d)
    credit = np.array([0.0 if k["credit"] == "none" else policy["credit"][k["credit"]] for k in kind])
    capped = c.over_cap.to_numpy(bool) if run.get("mining_credit_cap_m") else np.zeros(len(c), bool)
    cut = capped[:, None] & (long >= run.get("from", 9999))
    credits = np.where(cut, 0.0, credit[:, None]) * np.array([settings.credit_kept(run, long, m) for m in c.move])
    cp = reg["carbon_price"]["value"]
    price = np.minimum(cp["cap"], cp["start"] * (1 + cp["growth"]["central"]) ** (long - s))
    if run.get("carbon_at_cap"):
        price = np.where(long >= run["from"], cp["cap"], price)
    t = np.where(petrol, cfg["tonnes_per_kl"]["petrol"], cfg["tonnes_per_kl"]["diesel"])
    carbon = price[None] * (t * c.safeguard.to_numpy(float))[:, None] / 1000       # A$ a litre
    size = max(len(q) for q in (extra, ramp, rate, power, fuel))
    rate = np.broadcast_to(rate, (size, len(c)))
    rd, clean = reg["renewable_diesel"]["value"], clean_price.from_register(reg, long)
    more_ = np.maximum(0, clean[None, None] - d[..., None])                       # above diesel, A$ a litre
    mix = settings.blend(run, long)[None] * ~petrol[:, None]
    net = fuel[..., None] - ahead((credits - carbon * (1 - mix))[None], rate, x["pay"], years) \
        + ahead(mix[None] * more_, rate, x["pay"], years)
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
    scale = 0.0 if run.get("lost") == "none" else pick(lost["range"], "lost")[..., None] * run.get("days_times", 1.0)
    worth = np.array([lost["moves"][m]["value"] for m in c.move])
    if run.get("lost") == "profit":
        worth = worth * lost["profit"]["other"]
    stop = {k: (worth * np.array([lost["moves"][m][k] for m in c.move]))[None, :, None] * scale
            for k in OPTIONS}
    # A smaller open cut also converts as a whole: site works and trucks scrapped early, for each truck. Its support machines can then plug in, which counts towards the choice.
    con = reg["site_conversion"]["value"]["small"]
    whole = np.array([con[m]["works"] + con[m]["written_off"] * v[m]["price"] if m in con else 0.0
                      for m in c.move])[None, :, None]
    spare = np.array([1 + k.get("spare", more["spare_battery_vehicles"]) for k in kind])[None, :, None]
    idle = np.array([1 + swap["extra_vehicles"]["mine" if "spare" in k else "other"] for k in kind])[None, :, None]
    station = (x["charger"] * annuity(rate, 15))[..., None]
    drive = kl * x["kwh"][None, :, None] * power[..., None] / 1000
    keep = upkeep * (1 - x["saving"][None, :, None])
    out = {"diesel": p * own + kl * net + upkeep,
           "battery": spare * p * (1 + gap) * own + keep + drive - kl * air + station
           + (stop["battery"] + whole) * own}
    never = np.full((1, len(c), years), 1e9)
    has = np.array([m in swap["moves"] for m in c.move])
    out["swap"] = np.where(
        has[None, :, None], idle * p
        * (1 + gap * pick(swap["added_price"], "swap")[..., None]) * own + keep + drive * swap["power"]
        - kl * air + station * swap["station"] + (stop["swap"] + whole) * own, never)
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
                               + (stop["hydrogen"] + whole) * own, 1e9)
    now = np.arange(s, e + 1)
    reach = np.clip((now - s) / (cfg["suits_by"] - s), 0, 1)
    lasts = np.ones((len(c), years)) if lasting is None else lasting

    def path(pairs):
        lo, hi = np.array(pairs, float).T
        return (lo[:, None] + (hi - lo)[:, None] * reach) * lasts
    near = band == "near"
    ours = run.get("servo") == "own"             # long trips decided here, not by SERVO
    # Work far from base takes its electric share from SERVO, so it is left out of the choice here.
    fixed = path([dist["suits"][dist["types"][m]] if n else dist["suits_far"][dist["types"][m]] if b == "far"
                  else k["suits"] for m, n, b, k in zip(c.move, near, band, kind)])
    swaps = path([swap["moves"][m]["suits"] if h else (0, 0) for m, h in zip(c.move, has)])
    here = ((band != "far") | ours)[:, None]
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
    dearer = clean[None, None, :years] - d[..., None]
    burn = carbon[None, :, :years]
    rd_share = 1 / (1 + np.exp(np.clip((dearer - burn) / (rd["spread"] * fuel[..., None]), -60, 60)))
    rd_share = np.where(petrol[None, :, None], 0.0, rd_share)
    rd_share = np.maximum(rd_share, mix[None, :, :years])
    buy = {"diesel": p * np.ones_like(gap[:1]), "battery": spare * p * (1 + gap),
           "swap": idle * p * (1 + gap * pick(swap["added_price"], "swap")[..., None]),
           "hybrid": p * (1 + hz["extra"][None, :, None] * (1 - hyb["extra_fall"]) ** y), "hydrogen": p * (1 + cell)}
    plugs = {"battery": 1.0, "swap": swap["station"], "hybrid": hyb["charger"]}
    each = {"buy": buy, "charger": {k: q * x["charger"][None, :, None] for k, q in plugs.items()},
            "keep": upkeep, "saving": x["saving"][None, :, None], "power": power[..., None], "gas": gas,
            "liquid": fuel[..., None] - np.where([k["credit"] == "none" for k in kind], more["excise"],
                                                 credit)[None, :, None],
            "whole": whole}
    return out, {"suits": suits, "limits": limits, "renewable": rd_share, "kwh": x["kwh"],
                 "turnover": x["turnover"], "tonnes": t, "kg": h2["kg_per_litre"], "voucher_k": paid,
                 "dearer": dearer, "cut": trim, "plug": plug, "stop": stop, "each": each}


def simulate(c: pd.DataFrame, size: np.ndarray, reg: dict, run: dict, policy: dict, cfg: dict,
             u: dict | None = None, lasting: np.ndarray | None = None, servo: dict | None = None,
             ready: dict | None = None) -> dict:
    """c needs move, vehicles, ml (fuel today), over_cap, safeguard, kl_each. size: groups x years, or
    draws x groups x years. servo: electric share of long trips by run and truck type, from SERVO. ready: for
    groups of support machines at large mines, the share of their work at sites that have converted, draws x
    years. Support machines can take electric options only at a converted site."""
    cost, z = costs(c, reg, run, policy, cfg, u, lasting)
    pairs = support_pairs(c)
    for g, h, litres in pairs:              # haulage counts what its support machines would save
        gain = np.maximum(0, np.minimum(cost["diesel"], cost["hybrid"])[:, h] - cost["battery"][:, h])
        gain = gain * z["suits"]["battery"][:, h] * litres / c.kl_each.iloc[h]
        for k in ("battery", "swap", "hydrogen"):
            cost[k][:, g] = cost[k][:, g] - gain
    v = reg["vehicle_costs"]["value"]
    far = (c.band.eq("far") if "band" in c else pd.Series(False, c.index)).to_numpy()
    named = c.named if "named" in c else [False] * len(c)
    now = np.where(far, 0.0, [v[m].get("now_named", v[m]["now"]) if n else v[m]["now"] for m, n in zip(c.move, named)])
    years = np.arange(cfg["start"], cfg["end"] + 1)
    floor = settings.least_electric(run, reg["purchase_rules"]["value"], c.move, years)[None]
    pick = reg["choice"]["value"]
    spread = np.interp(years, [cfg["start"], cfg["suits_by"]], [pick["spread"], pick["spread_later"]])[None, None]
    shares = options.split(cost, z["suits"], z["limits"], spread)
    # A rule cannot make a battery do work it is not suited to. That work is left for clean fuel.
    able = np.maximum(z["suits"]["battery"], z["suits"]["swap"])
    shares = options.at_least(shares, np.minimum(floor, able))
    shape = np.broadcast_shapes(*(q.shape for q in shares.values()), (len(size) if size.ndim == 3 else 1, 1, 1))
    shares = {k: np.broadcast_to(q, shape) for k, q in shares.items()}
    shares = {k: q.copy() for k, q in shares.items()}

    def gate(h, open_):
        for k in ("battery", "swap", "hydrogen"):
            shut = shares[k][:, h] * (1 - open_)
            shares[k][:, h] -= shut
            back[:, h] += shut
    back = np.zeros(shape)
    for h, open_ in (ready or {}).items():
        gate(h, open_)
    for g, h, _ in pairs:
        gate(h, options.roll(now[[g]], z["turnover"][[g]], size[..., [g], :], {
            k: q[:, [g]] for k, q in shares.items()})["electric_share"][:, 0])
    # What a site that has not converted would have bought: hybrids or diesel, in the usual proportions.
    free = options.split({k: cost[k] for k in ("diesel", "hybrid")}, z["suits"], z["limits"], spread)
    for k in ("diesel", "hybrid"):
        shares[k] += back * free[k]
    # Light and middle users buy trucks that harder working fleets sell on, so they follow with a lag.
    used = c.used.to_numpy(int) if "used" in c else np.full(len(c), -1)
    for step in (1, 2):
        ahead_ = options.roll(now, z["turnover"], size, shares)["leaving"]
        for g in np.flatnonzero(used >= 0):
            if (c.tier.iloc[g] == 1) == (step == 1):
                whole = np.maximum(sum(q[:, used[g]] for q in ahead_.values()), 1e-12)
                for k in shares:
                    shares[k][:, g] = ahead_[k][:, used[g]] / whole
    out = options.roll(now, z["turnover"], size, shares)
    out.pop("leaving")
    new = (used < 0)[None, :, None]                # second-hand trucks are not new purchases
    bought = {k: out["bought"] * shares[k] * new for k in ("diesel", *OPTIONS)}
    if servo is not None and far.any() and run.get("servo") != "own":
        types = reg["truck_distance"]["value"]["types"]
        for g in np.flatnonzero(far):
            lo, mid, hi = servo[run.get("servo", "current")][types[c.move.iloc[g]]]
            e = mid[None] if u is None else tri(lo[None], mid[None], hi[None], u["servo"])
            whole = sum(out[k][:, g] for k in ("diesel", *OPTIONS))
            for k in ("diesel", "swap", "hybrid", "hydrogen"):
                out[k][:, g] *= 1 - e
            out["battery"][:, g] = e * whole
            buys = sum(bought[k][:, g] for k in bought)
            for k, v_ in bought.items():
                v_[:, g] = v_[:, g] * (1 - e) if k != "battery" else e * buys
    per = (c.ml / np.maximum(1 - now, 1e-9)).to_numpy()[None, :, None]        # ML if none were electric
    electric = out["battery"] + out["swap"]
    liquid = (out["diesel"] + out["hybrid"] * (1 - z["cut"])) * per
    out["electric"] = electric
    out["all_diesel_ml"] = sum(out[k] for k in ("diesel", *OPTIONS)) * per
    out["hybrid_ml"] = out["hybrid"] * z["cut"] * per          # diesel saved by hybrids
    out["electric_ml"] = electric * per                        # diesel saved by battery vehicles
    out["hybrid_work_ml"] = out["hybrid"] * per                # work done by hybrids, as all-diesel fuel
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
    out["cost_m"] = resources(c, z, out, bought, reg, liquid, electric, per)
    return out | {"cost": cost, "sales": shares, "able": able}


REASONS = ("site", "long", "unsuited", "cost", "old", "fixed")


def reasons(c: pd.DataFrame, o: dict, ready: dict, step: int, run: dict) -> pd.DataFrame:
    """Why each group still burns liquid fuel in one year, central case, ML. Work that is not electric is
    split in order: the mine around it has not converted, a long trip that follows SERVO's share, no battery
    machine can do it, buyers still choose diesel or hybrid, and older vehicles bought before the change."""
    used = c.used.to_numpy(int) if "used" in c else np.full(len(c), -1)
    band = c.band.to_numpy() if "band" in c else np.full(len(c), "")
    rows = []
    for g in range(len(c)):
        whole = max(sum(o[k][0, g, step] for k in ("diesel", *OPTIONS)), 1e-12)
        rest = max(0.0, 1 - (o["electric"][0, g, step] + o["hydrogen"][0, g, step]) / whole)
        burnt, top = o["fossil_ml"][0, g, step], rest
        first = g                                   # the fleet that buys these trucks new
        while used[first] >= 0:
            first = used[first]
        able = o["able"][0, first, step]
        sold = sum(o["sales"][k][0, first, step] for k in ("battery", "swap", "hydrogen"))
        open_ = float(np.asarray(ready[g]).mean(0)[step]) if g in ready else 1.0
        far = band[g] == "far" and run.get("servo") != "own"
        got = {}
        for name, share in (("long", float(far)), ("site", 1 - open_), ("unsuited", open_ * (1 - able)),
                            ("cost", open_ * able - sold), ("old", 1.0), ("fixed", 0.0)):
            got[name] = min(rest, max(0.0, share))
            rest -= got[name]
        rows.append({"move": c.move.iloc[g], **{k: q * burnt / max(top, 1e-12) for k, q in got.items()}})
    return pd.DataFrame(rows).groupby("move", as_index=False).sum()


def why_left(g: pd.DataFrame, s: pd.DataFrame, m: pd.DataFrame, o: dict, h: dict, conv: dict,
             nat: pd.DataFrame, run: dict, cfg: dict) -> pd.DataFrame:
    """Diesel still burnt in 2050 by kind of work and reason, as emissions, kt. Haulage at large mines that
    have not converted is one reason. Generators and pumps have no option under current settings."""
    step = cfg["end"] - cfg["start"]
    t = reasons(g, o, {i: q["ready"] for i, q in conv.items()}, step, run).set_index("move")
    end = nat[nat.step.eq(step)].groupby("move").emissions_kt.sum()
    for name, why in (("large_haul", "site"), ("fixed", "fixed")):
        t.loc[name] = 0.0
        t.loc[name, why] = 1.0
    t = t.mul(end.reindex(t.index) / t.sum(axis=1), axis=0)
    return t.rename_axis("move").reset_index()


def resources(c: pd.DataFrame, z: dict, out: dict, bought: dict, reg: dict, liquid: np.ndarray,
              electric: np.ndarray, per: np.ndarray) -> np.ndarray:
    """Yearly cost to the economy, A$ million: vehicles and chargers spread over their lives, energy without
    excise, upkeep and lost output. Vehicles bought before 2026 are left out, as they are the same in
    every run. Long trips that follow SERVO's share have no purchases of their own here."""
    e, r = z["each"], reg["social_rate"]["value"]
    many = c.vehicles.to_numpy()[None, :, None] / 1000
    chain = c.years.gt(0).to_numpy() if "years" in c else np.zeros(len(c), bool)
    last = np.where(chain, reg["truck_distance"]["value"]["whole_life"], z["turnover"]).astype(int)
    flat = r / (1 - (1 + r) ** -last.astype(float))
    lump = sum(bought[k] * (e["buy"][k] + e["charger"].get(k, 0.0) * last[None, :, None] / 15
                            + (e["whole"] if k in ("battery", "swap", "hydrogen") else 0.0))
               for k in bought) * many
    run = lump.cumsum(-1)
    for g, n in enumerate(last):
        if n < run.shape[-1]:
            run[:, g, n:] -= lump[:, g].cumsum(-1)[:, :-n]
    fuel = liquid * e["liquid"] + out["renewable_ml"] * z["dearer"]
    power = (electric + out["hybrid"] * z["plug"]) * per * z["kwh"][None, :, None] * e["power"] / 1000
    gas = out["hydrogen_kt"] * e["gas"]
    whole = sum(out[k] for k in ("diesel", *OPTIONS))
    keep = (whole - (electric + out["hydrogen"]) * e["saving"]) * e["keep"] * many
    return run * flat[None, :, None] + fuel + power + gas + keep + out["lost_m"]


def support_pairs(c: pd.DataFrame) -> list[tuple[int, int, float]]:
    """Rows of small surface mines' haulage and support machines that go together, and the support machines'
    fuel for each haul truck, kL."""
    if "big" not in c:
        return []
    key = [k for k in KEY if k != "move"]
    haul = {tuple(r): i for i, r in enumerate(c[key].itertuples(index=False)) if c.move.iloc[i] == "pit_haul"}
    out = []
    for h, r in enumerate(c[key].itertuples(index=False)):
        if c.move.iloc[h] == "mine_support" and tuple(r) in haul:
            g = haul[tuple(r)]
            out.append((g, h, c.ml.iloc[h] / c.ml.iloc[g] * c.kl_each.iloc[g]))
    return out


def site_groups(master: pd.DataFrame, classes: pd.DataFrame, road_sites: set, cfg: dict,
                mines: dict, over: set, ends: pd.DataFrame, fixed: pd.Series | None = None) -> pd.DataFrame:
    """Fuel at each named site by kind of work. fixed: share of a site's diesel that generators burn. Fuel with no vehicle type (generators, pumps, ships) is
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
        still = 0.0 if fixed is None else float(fixed.get(r.site_id, 0.0))
        got = {k: v * ml * (1 - still) for k, v in part.items()}
        if still:
            got["fixed"] = got.get("fixed", 0.0) + ml * still
        code = str(r.anzsic).lstrip("0")
        if code[:2] == "47":
            got["trains"] = rail
        elif r.site_id in road_sites:
            got["long_freight"] = rail
        who = owner(r.responsible_emitter if isinstance(r.responsible_emitter, str) else "", mines)
        main = max(who, key=who.get)
        mine = code[:1] in ("6", "7", "8") or "trains" in got
        rows += [{"site_id": r.site_id, "move": k, "ml": v, "over_cap": bool(mine and main in over),
                  "safeguard": "Safeguard" in str(r.source_list), "kind": shuts.get(r.site_id, ""),
                  "big": k == "mine_support" and c == "open_cut"} for k, v in got.items() if v > 0]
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
    b["big"] = False
    out = pd.concat([g.assign(named=True), b.assign(named=False)], ignore_index=True)
    v = reg["vehicle_costs"]["value"]
    kl = m.fuel_ml * 1000 / m.vehicles
    kl["pit_haul"] = haul_kl
    now = pd.Series([v[k].get("now_named", v[k]["now"]) if n else v[k]["now"] for k, n in zip(out.move, out.named)], out.index)
    out["kl_each"] = out.move.map(kl) / (1 - now)
    out["vehicles"] = out.ml * 1000 / out.move.map(kl)
    out["band"], out["use"] = "", 1.0
    return by_distance(out, reg)


def by_distance(g: pd.DataFrame, reg: dict) -> pd.DataFrame:
    """Road trucks away from named sites, split by distance from base and by how hard they work. In most
    fleets a truck starts in the hardest working third, then is sold on to the middle and the lightest."""
    d = reg["truck_distance"]["value"]
    rows = []
    for r in g.to_dict("records"):
        kind = d["types"].get(r["move"])
        if kind is None or r["named"]:
            rows.append(r | {"tier": 0, "used": -1, "years": 0})
            continue
        near = d["near"].get(r["move"], d["near"][kind])          # share of kilometres
        far = d["far_km"][kind]
        trucks = near / (near + (1 - near) / far)                 # share of trucks
        chain = r["move"] in d["sold_on"]
        uses = d["use_sold_on"] if chain else d["use"]
        for band, km, n in (("near", near, trucks), ("far", 1 - near, 1 - trucks)):
            if not km:
                continue
            for i, use in enumerate(uses):
                part = use / sum(uses)
                each = km / n * use * len(uses) / sum(uses)
                rows.append(r | {"band": band, "use": each, "ml": r["ml"] * km * part,
                                 "vehicles": r["vehicles"] * n / len(uses), "kl_each": r["kl_each"] * each,
                                 "tier": i, "used": len(rows) + 1 if chain and i < 2 else -1,
                                 "years": d["years_sold_on"][i] if chain else 0})
    return pd.DataFrame(rows)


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
        s = sites[(sites[KEY] == [getattr(r, k) for k in KEY]).all(axis=1)]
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


LINKS = {"Diesel price": "diesel_price", "Electricity price": "power", "Return buyers need": "hurdle",
         "Output lost while converting": "lost", "Added cost of battery swap": "swap",
         "Fuel a hybrid saves": "hybrid"}


def link(u: dict) -> dict:
    """The large mine run shares its draws with the rest, so a high diesel price is high for all."""
    return {name: u[k] for name, k in LINKS.items()}


def plug_in(m: pd.DataFrame, reg: dict, policy: dict, cfg: dict, kl_each: float, part: float, long: int):
    """Makes the function that gives the yearly saving at each large mine if its support machines that suit
    batteries run on them, A$ million (draws x mines x years), against the cheaper of diesel and hybrid. Only a
    converted site can plug them in. part: support machines' share of site diesel. After the last year the
    saving is held."""
    c = pd.DataFrame({"move": "mine_support", "over_cap": [False, True], "safeguard": True, "kl_each": kl_each,
                      "ml": 1.0, "vehicles": 1.0})
    which, ml = m.over_cap.astype(int).to_numpy(), m.diesel_ml.to_numpy() * part

    def saving(run, drawn=None):
        u = drawn and {k: drawn[name][:, :1] for name, k in LINKS.items() if k != "lost"}
        cost, z = costs(c, reg, run, policy, cfg, u)
        other = cost["diesel"] if run.get("battery_only") else np.minimum(cost["diesel"], cost["hybrid"])
        each = np.maximum(0, other - cost["battery"]) / kl_each * z["suits"]["battery"]            # A$ m per ML
        each = np.concatenate([each, np.repeat(each[..., -1:], long - each.shape[-1], -1)], -1)
        return each[:, which] * ml[None, :, None]
    return saving


def converted(h: dict, m: pd.DataFrame, sites: pd.DataFrame, g: pd.DataFrame, mean: bool) -> dict:
    """For each group of support machines at large mines: the share of its work at sites that have converted
    (ready) and the same with machines renewed over the years since (ramp), draws x years. Work that moves to a new
    mine counts as converted if that mine is electric. mean: use the average of all draws."""
    b = sites[sites.big].set_index("site_id").reindex(m.site_id)
    if b.ml.isna().any():
        raise ValueError("a large mine has no support machines")
    group = pd.MultiIndex.from_frame(b[KEY])
    ml, out = b.ml.to_numpy()[None, :, None], {}
    new = (h["new_electric"] > 0).astype(float)
    fresh = {"ready": new, "ramp": new}
    for i in np.flatnonzero(g.big):
        on = np.flatnonzero(group == tuple(g.loc[i, KEY]))
        still = (h["work"][:, on] > 0) * ml[:, on]
        coal = g.kind[i] == "coal"
        top = {k: h[k][:, on] * ml[:, on] + (0 if coal else fresh[k][:, on] * ml[:, on]) for k in fresh}
        low = still if coal else np.broadcast_to(ml[:, on], still.shape)
        if mean:
            low, top = low.mean(0, keepdims=True), {k: v.mean(0, keepdims=True) for k, v in top.items()}
        out[i] = {k: v.sum(1) / np.maximum(low.sum(1), 1e-9) for k, v in top.items()}
    return out


def big_support(s: pd.DataFrame, m: pd.DataFrame, g: pd.DataFrame, size: np.ndarray, o: dict, never: dict,
                conv: dict, h: dict, mean: bool) -> dict:
    """Support machines at each large mine: draws x mines x years. A site's result lies between that of a
    site that never converts and its group's, by how long ago the site converted. never: result of simulate
    for the big groups alone, with no site converted."""
    b = s[s.big].set_index("site_id").reindex(m.site_id)
    rows = np.flatnonzero(g.big)
    at = pd.MultiIndex.from_frame(g.loc[rows, KEY]).get_indexer(pd.MultiIndex.from_frame(b[KEY]))
    size = (size if size.ndim == 3 else size[None])
    if mean:
        size = size.mean(0, keepdims=True)
    unit = np.maximum(size[:, rows], 1e-9) * g.ml.to_numpy()[None, rows, None]
    open_, ramp = (h["work"] > 0).astype(float), h["ramp"]
    if mean:
        open_, ramp = open_.mean(0, keepdims=True), ramp.mean(0, keepdims=True)
    group_ramp = np.stack([conv[i]["ramp"] for i in rows], 1)
    ml, out = b.ml.to_numpy()[None, :, None], {}
    for k in SITE_KEYS:
        if not mean and k != "fossil_ml":
            continue
        f, f0 = o[k][:, rows] / unit, never[k] / unit
        per = np.where(group_ramp > 1e-6, (f - f0) / np.maximum(group_ramp, 1e-6), 0.0)
        out[k] = ml * np.maximum(0, f0[:, at] * open_ + per[:, at] * ramp)
    return out


def national(g: pd.DataFrame, size: np.ndarray, o: dict, haul: dict, fixed: dict,
             renewable: np.ndarray, tonnes: float) -> pd.DataFrame:
    """Central result by kind of work and year. Work at a mine that closes moves to another mine with the
    average mix, except coal, which ends. haul: large mine totals by year. fixed: generators and pumps
    by year, from fixed_plant."""
    n = o["battery"].shape[-1]
    work = (size if size.ndim == 3 else size[None]).mean(0)
    rows = []
    for i, r in enumerate(g.itertuples()):
        rows.append(pd.DataFrame({
            "move": r.move, "band": r.band, "step": range(n), "work": r.vehicles * work[i],
            **{k: o[k].mean(0)[i] * r.vehicles for k in ("electric", *OPTIONS)},
            **{k: o[k].mean(0)[i] for k in ("fossil_ml", "renewable_ml", "power_gwh", "emissions_kt",
                                            "lost_m", "cost_m", "all_diesel_ml", "hybrid_ml", "electric_ml")}}))
    for name, h in (("large_haul", haul), ("fixed", fixed)):
        left = h["liquid"]
        rows.append(pd.DataFrame({
            "move": name, "band": "", "step": range(n), "work": h.get("work", 0.0),
            **{k: h.get(k, 0.0) for k in ("electric", *OPTIONS, "power_gwh", "lost_m", "cost_m",
                                         "all_diesel_ml", "hybrid_ml", "electric_ml")},
            "fossil_ml": left * (1 - renewable), "renewable_ml": left * renewable,
            "emissions_kt": left * (1 - renewable) * tonnes}))
    return pd.concat(rows).groupby(["move", "band", "step"], as_index=False).sum()


def fixed_plant(ml: np.ndarray, reg: dict, run: dict, years: np.ndarray, green: np.ndarray,
                dearer: np.ndarray, credit: float) -> dict:
    """Generators, pumps and processing that burn diesel at sites. They keep burning it unless a rule moves
    them to grid power or to solar and batteries on site."""
    f, r = reg["fixed_plant"]["value"], reg["social_rate"]["value"]
    e = settings.along(run["fixed_electric"], years) if "fixed_electric" in run else np.zeros(len(years))
    net = reg["diesel_price"]["value"]["central"] - credit         # credit equals excise
    left = ml * (1 - e)
    capital = f["capital"] * r / (1 - (1 + r) ** -f["life"])
    return {"liquid": left, "all_diesel_ml": ml, "electric_ml": ml * e, "power_gwh": ml * e * f["kwh_per_litre"],
            "cost_m": left * (net + green * dearer) + ml * e * (capital + f["kwh_per_litre"] * f["power"] / 1000)}


def haul_total(h: dict, coal: np.ndarray) -> dict:
    """Haulage at every large mine by draw and year. Work at mines other than coal that close moves to new
    mines, which choose their trucks afresh."""
    new = {"liquid": "new_ml", "work": "new_work", "power_gwh": "new_gwh", "electric": "new_electric",
           "battery": "new_electric", "hybrid": "new_hybrid"}
    out = {}
    for name in ("liquid", "work", "power_gwh", "lost_m", "cost_m", "works_paid_m", "all_diesel_ml", "hybrid_ml",
                 "electric_ml", "electric", *OPTIONS):
        out[name] = h["diesel_ml" if name == "liquid" else name].sum(1)
        if name in new:
            out[name] = out[name] + h[new[name]][:, ~coal].sum(1)
    return out


SITE_KEYS = ("fossil_ml", "renewable_ml", "power_gwh", "hydrogen_kt", "electric_ml", "hybrid_work_ml")


def by_site(s: pd.DataFrame, g: pd.DataFrame, size: np.ndarray, o: dict, spread: dict, size_r: np.ndarray,
            open_: pd.DataFrame, haul: dict, renewable: np.ndarray, tonnes: float,
            steps: list[int], support: dict, moved: np.ndarray, kwh: float) -> pd.DataFrame:
    """Each site takes the path of its groups, times the chance that it is still open. haul: by large mine,
    share of today's fuel still burnt and power drawn, by year. support: the same for support machines at
    those mines, from big_support, with low and high in ML. moved: share of generators and pumps on power
    by year, which take kwh for each litre."""
    key = g[g.named].reset_index().set_index(KEY)["index"]
    per = g.ml.to_numpy()
    mean = (size if size.ndim == 3 else size[None]).mean(0)
    unit = np.maximum(mean, 1e-9) * per[:, None]                  # today's fuel for the work still running
    ends_ = np.percentile(spread["fossil_ml"] / np.maximum(size_r, 1e-9), [10, 90], axis=0) \
        / per[None, :, None]
    named = s[~s.move.isin(["large_haul", "fixed"]) & ~s.big]
    at = key.reindex(pd.MultiIndex.from_frame(named[KEY])).to_numpy()
    f = s[s.move.eq("fixed")]
    everyone = np.ones(mean.shape[1])

    def chance(ids, y):
        return ids.map(open_.iloc[:, y]).fillna(everyone[y]).to_numpy(float)
    out = []
    for y in steps:
        still, ml = chance(named.site_id, y), named.ml.to_numpy()
        t = named[["site_id", "move"]].assign(step=y)
        for k in SITE_KEYS:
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
        h["electric_ml"], h["hybrid_work_ml"] = haul["electric_ml"][:, y], haul["hybrid_work_ml"][:, y]
        h["low_t"], h["high_t"] = (haul["ml"] * q[:, y] * (1 - renewable[y]) * tonnes * 1000
                                   for q in (haul["low"], haul["high"]))
        out.append(h)
        b = pd.DataFrame({"site_id": haul["sites"], "move": "mine_support", "step": y,
                          "lost_m": o["lost_m"].mean(0)[:, y][support["group"]] * support["part"]})
        for k in SITE_KEYS:
            b[k] = support[k][0, :, y]
        b["low_t"], b["high_t"] = (support[q][:, y] * tonnes * 1000 for q in ("low", "high"))
        out.append(b)
        still, ml = chance(f.site_id, y), f.ml.to_numpy()
        left_ = ml * (1 - moved[y])                      # generators and pumps not yet moved to power
        burnt = left_ * (1 - renewable[y])
        out.append(pd.DataFrame({
            "site_id": f.site_id, "move": "fixed", "step": y, "fossil_ml": burnt * still,
            "renewable_ml": left_ * still * renewable[y], "power_gwh": ml * still * moved[y] * kwh,
            "electric_ml": ml * still * moved[y], "hybrid_work_ml": 0.0, "hydrogen_kt": 0.0, "lost_m": 0.0,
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


def credits_kept_back(nat: pd.DataFrame, run: dict, reg: dict, policy: dict, years: np.ndarray) -> np.ndarray:
    """Fuel tax credits no longer paid by year, A$ million, on the liquid fuel still burnt."""
    v, out = reg["vehicle_costs"]["value"], np.zeros(len(years))
    for move, one in nat.groupby("move"):
        kind = v[move]["credit"] if move in v else "off_road"
        litres = (one.fossil_ml + one.renewable_ml).groupby(one.step).sum().to_numpy()
        out += litres * policy["credit"].get(kind, 0.0) * (1 - settings.credit_kept(run, years, move))
    return out


def scorecard(nat: pd.DataFrame, money: pd.DataFrame) -> pd.DataFrame:
    """Emissions cut and cost of each policy against current settings, 2026 to 2050, not discounted.
    money: run, public_bn (paid by government, negative if it saves), fuel_bn (paid by fuel users)."""
    total = nat.groupby("run").emissions_kt.sum() / 1000
    t = money.set_index("run").assign(cut_mt=total["current"] - total)
    then = nat[nat.year.eq(2040)].groupby("run").emissions_kt.sum() / 1000
    t["cut_2040_mt"] = then["current"] - then
    base = t.loc["current"]
    for k in ("public_bn", "fuel_bn", "cost_bn"):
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
    # The hardest working third buys most new trucks, so it stands for road trucks.
    pickd = g[g.band.eq("") | g.tier.eq(2)]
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
