"""The decision step for many mines and many random draws at once.

Same rules as engine.run, written on arrays of draws x mines x years, so that 2,000 draws of 92 mines
take seconds. tests/test_mines.py checks that both give the same answer."""
from __future__ import annotations

import numpy as np

from onsite.decision import options
from onsite.technology.costs import CHARGER_LIFE


def annuity(rate, years):
    return rate / (1 - (1 + rate) ** -years)


def weights(rate: np.ndarray, life: int) -> np.ndarray:
    """Discount weights over a truck's life, summing to one. Adds a last axis of length life."""
    w = (1 + rate[..., None]) ** -(np.arange(life) + 1.0)
    return w / w.sum(-1, keepdims=True)


def costs(x: dict, start: int, end: int) -> dict[str, np.ndarray]:
    """Yearly cost per diesel truck's work, A$ million, by option, for a purchase in each year.

    x holds arrays that broadcast to draws x mines: litres, diesel_truck, battery_truck, fall,
    kwh_per_litre, wear, per_hour, saving, litres_per_hour, charger, power, extra, diesel_price, rate,
    carbon_start, growth, carbon_cap, t_per_litre, credit, last_year, lost (revenue lost for each day of
    one truck's output times the range); plus cap_from (mines), carbon_from, life, and days, swap,
    hybrid and hydrogen settings. Costs sunk in the site must be paid back while it still runs."""
    life, years = x["life"], np.arange(start, end + 1)
    path = np.arange(start, end + life + 1)

    def wide(v):
        return np.broadcast_to(v, x["shape"])[..., None]
    w = weights(np.broadcast_to(x["rate"], x["shape"]), life)
    ahead = np.stack([path[i:i + life] for i in range(len(years))])           # years x life
    credit = x["credit"] * np.einsum("dml,myl->dmy", w, ahead[None] < x["cap_from"][:, None, None])
    fuel = wide(x["diesel_price"]) - credit
    market = np.minimum(x["carbon_cap"], x["carbon_start"] * (1 + x["growth"]) ** (path - 2026.0))
    market = np.where(path >= x["carbon_from"], x["carbon_cap"], market)      # draws x path
    carbon = np.einsum("dml,dyl->dmy", w, np.stack([market[:, i:i + life]
                                                    for i in range(len(years))], axis=1))
    lit, rate = wide(x["litres"]) / 1e6, wide(x["rate"])
    upkeep = lit * 1e6 / x["litres_per_hour"] * x["per_hour"] / 1e6
    burn = lit * (fuel + x["t_per_litre"] * carbon)
    pay = annuity(rate, life)
    left = np.maximum(1, wide(x["last_year"]) - years + 1)
    sunk, once = annuity(rate, np.minimum(CHARGER_LIFE, left)), annuity(rate, np.minimum(life, left))
    lost = {k: wide(x["lost"]) * v / 1000 * once for k, v in x["days"].items()}
    price = wide(x["battery_truck"]) * (1 - wide(x["fall"])) ** (years - 2026.0)
    save, kwh = 1 - wide(x["saving"]), lit * wide(x["kwh_per_litre"])
    power, wear, charger = wide(x["power"]) / 1000, wide(x["wear"]), wide(x["charger"])
    truck = wide(x["diesel_truck"])
    n = 1 + wide(x["extra"])
    out = {"diesel": burn + upkeep + truck * pay, "running": burn + upkeep,
           "battery": n * price * pay + kwh * (power + wear) + n * upkeep * save + n * charger * sunk
           + lost["battery"]}
    s, h, g = x["swap"], x["hybrid"], x["hydrogen"]
    m = 1 + s["extra_vehicles"]["mine"]
    out["swap"] = m * (truck + (price - truck) * wide(x["swap_price"])) * pay \
        + kwh * (power * s["power"] + wear) + m * upkeep * save + m * charger * s["station"] * sunk \
        + lost["swap"]
    kit = wide(x["kit"]) * (1 - h["extra_fall"]) ** (years - 2026.0)
    cut = np.minimum(0.95, h["cut"] * wide(x["cut_range"]))
    half = burn * (1 - cut) + upkeep + h["plug"] * kwh * (power + wear)
    fixed = charger * h["charger"] * sunk + lost["hybrid"]
    out["hybrid"] = half + (truck + kit) * pay + fixed
    short = annuity(rate, np.minimum(life // 2, left))
    out["refit"] = half + kit * short + charger * h["charger"] * sunk + wide(x["lost"]) \
        * x["days"]["hybrid"] / 1000 * short
    cell = truck * (1 + g["extra"]["central"] * (1 - g["extra_fall"]) ** (years - 2026.0))
    gas = g["price"]["central"] * (1 - g["fall"]) ** (years - 2026.0)
    out["hydrogen"] = cell * pay + upkeep + lit * g["kg_per_litre"] * gas + lost["hydrogen"]
    return out


def run(trucks, due, last_year, available, cost: dict, choice: dict, life: int, start: int,
        end: int, plan=None, extra: dict | None = None, days: dict | None = None) -> dict[str, np.ndarray]:
    """trucks and last_year: draws x mines. due: draws x mines x years from start, long enough for any
    first due date. available, and choice's rollout_years: draws x 1. plan: mines x years, share of the
    fleet that goes battery whatever the cost. extra: the options beside battery, each with its first
    year, years to full supply, share of work it suits and mine life it needs. A hybrid can also be
    fitted to a diesel truck half way through its life.

    Returns trucks by option, "due", and "lost_days", the truck days of output lost to switching, from
    days for each option."""
    extra, days = extra or {}, days or {}
    n, years = end - start + 1, range(start, end + 1)
    names = ["diesel", "battery", *extra]
    held = {"diesel": np.zeros((*trucks.shape, max(n + life + 1, due.shape[-1])))}
    held["diesel"][..., :due.shape[-1]] = due
    held |= {k: np.zeros_like(held["diesel"]) for k in names[1:]}
    stock = {k: trucks.copy() if k == "diesel" else np.zeros_like(trucks) for k in names}
    full = choice["rollout_years"]
    out = {k: np.zeros((*trucks.shape, n)) for k in (*names, "due", "lost_days")}
    ones = np.ones_like(trucks)
    for i, y in enumerate(years):
        c = {k: v[..., i] for k, v in cost.items()}
        open_, left = y <= last_year, last_year - y + 1
        for z in held.values():
            z *= open_[..., None]
        stock = {k: v * open_ for k, v in stock.items()}
        falling, renew = held["diesel"][..., i].copy(), {}
        for k in names:
            renew[k] = held[k][..., i].copy() if k in options.ELECTRIC else 0.0
            if k in ("hybrid", "hydrogen"):
                falling += held[k][..., i]
                stock[k] = stock[k] - held[k][..., i]
            held[k][..., i] = 0
            if k in options.ELECTRIC:             # a battery site has its chargers, so it stays battery
                held[k][..., i + life] += renew[k]
        stock["diesel"] = trucks * open_ - sum(stock[k] for k in names[1:]) - falling
        can = open_ & (y >= available) & (left >= choice["min_years_left"])
        if plan is not None:
            most = np.minimum(plan[:, i] * trucks, stock["diesel"] + falling)
            planned = most.copy()
            first = np.minimum(falling, most)
            falling, rest = falling - first, most - first
            held["diesel"], _ = take(held["diesel"], rest)
            stock["diesel"] = stock["diesel"] - rest
        else:
            planned = np.zeros_like(trucks)
        since = y - available
        limits = {"battery": np.where(can, options.s_curve(since, full), 0.0)}
        suits = {"battery": np.where(can, ones, 0.0)}
        for k, v in extra.items():
            on = open_ & (y >= v["from"]) & (left >= v["needs"])
            limits[k] = np.where(on, options.s_curve(y - v["from"], v["ramp"]), 0.0)
            suits[k] = np.where(on, v["suits"], 0.0)
        got = options.split({"diesel": c["diesel"]} | {k: c[k] for k in names[1:]}, suits, limits,
                            choice["spread"])
        new = {k: falling * got[k] for k in names}
        pair = [k for k in names if k in options.ELECTRIC]
        best = np.minimum.reduce([np.where(k == "battery" or suits[k] > 0, c[k], np.inf) for k in pair])
        early = np.where(can & (best < c["running"]) & (since >= full),
                         np.minimum(choice["early_share"] * trucks, held["diesel"].sum(-1)), 0.0)
        held["diesel"], _ = take(held["diesel"], early)
        stock["diesel"] = stock["diesel"] - early
        by = sum(got[k] for k in pair)
        for k in pair:
            new[k] = new[k] + early * np.where(by > 0, got[k] / np.maximum(by, 1e-12), k == "battery")
        new["battery"] = new["battery"] + planned
        refit = 0.0
        if "hybrid" in extra:
            mid = held["diesel"][..., i + life // 2]
            z = np.clip((c["refit"] - c["running"]) / (choice["spread"] * c["running"]), -60, 60)
            refit = mid * suits["hybrid"] * np.minimum(1 / (1 + np.exp(z)), limits["hybrid"])
            held["diesel"][..., i + life // 2] -= refit
            held["hybrid"][..., i + life // 2] += refit
            stock["diesel"], stock["hybrid"] = stock["diesel"] - refit, stock["hybrid"] + refit
        for k in names:
            held[k][..., i + life] += new[k]
            stock[k] = stock[k] + new[k]
            out[k][..., i] = stock[k]
        out["due"][..., i] = falling
        out["lost_days"][..., i] = sum(new[k] * days.get(k, 0) for k in names[1:]) \
            + refit * days.get("hybrid", 0)
    return out


def take(due: np.ndarray, amount: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Take this many trucks from the schedule, earliest due first."""
    if not amount.any():
        return due, amount
    before = np.cumsum(due, -1) - due
    gone = np.clip(amount[..., None] - before, 0, due)
    return due - gone, gone


def hold(due: np.ndarray, years: int, start: int, until: int) -> np.ndarray:
    """Trucks falling due before a year run on for a few more years."""
    out = np.zeros((*due.shape[:-1], due.shape[-1] + years))
    k = max(0, until - start)
    out[..., k:due.shape[-1]] = due[..., k:]
    out[..., years:years + k] += due[..., :k]
    return out
