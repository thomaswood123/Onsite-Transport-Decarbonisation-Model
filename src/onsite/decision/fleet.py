"""The decision step for many mines and many random draws at once.

Same rules as engine.run, written on arrays of draws x mines x years, so that 2,000 draws of 92 mines
take seconds. tests/test_mines.py checks that both give the same answer."""
from __future__ import annotations

import numpy as np

from onsite.technology.costs import CHARGER_LIFE


def annuity(rate, years):
    return rate / (1 - (1 + rate) ** -years)


def weights(rate: np.ndarray, life: int) -> np.ndarray:
    """Discount weights over a truck's life, summing to one. Adds a last axis of length life."""
    w = (1 + rate[..., None]) ** -(np.arange(life) + 1.0)
    return w / w.sum(-1, keepdims=True)


def costs(x: dict, start: int, end: int) -> dict[str, np.ndarray]:
    """Yearly cost per diesel truck's work, A$ million, for a purchase in each year.

    x holds arrays that broadcast to draws x mines: litres, diesel_truck, battery_truck, fall,
    kwh_per_litre, wear, per_hour, saving, litres_per_hour, charger, power, extra, diesel_price, rate,
    carbon_start, growth, carbon_cap, t_per_litre, credit; plus cap_from (mines), carbon_from and
    life."""
    life, years = x["life"], np.arange(start, end + 1)
    path = np.arange(start, end + life + 1)
    w = weights(np.broadcast_to(x["rate"], x["shape"]), life)
    ahead = np.stack([path[i:i + life] for i in range(len(years))])           # years x life
    credit = x["credit"] * np.einsum("dml,myl->dmy", w, ahead[None] < x["cap_from"][:, None, None])
    fuel = np.broadcast_to(x["diesel_price"], x["shape"])[..., None] - credit
    market = np.minimum(x["carbon_cap"], x["carbon_start"] * (1 + x["growth"]) ** (path - 2026.0))
    market = np.where(path >= x["carbon_from"], x["carbon_cap"], market)      # draws x path
    carbon = np.einsum("dml,dyl->dmy", w, np.stack([market[:, i:i + life]
                                                    for i in range(len(years))], axis=1))
    lit = np.broadcast_to(x["litres"], x["shape"])[..., None] / 1e6
    upkeep = lit * 1e6 / x["litres_per_hour"] * x["per_hour"] / 1e6
    running = lit * fuel + upkeep + lit * x["t_per_litre"] * carbon
    n = 1 + np.broadcast_to(x["extra"], x["shape"])[..., None]
    price = np.broadcast_to(x["battery_truck"], x["shape"])[..., None] \
        * (1 - np.broadcast_to(x["fall"], x["shape"])[..., None]) ** (years - 2026.0)
    pay = annuity(np.broadcast_to(x["rate"], x["shape"]), life)[..., None]
    power = (np.broadcast_to(x["power"], x["shape"]) / 1000 + x["wear"])[..., None]
    battery = n * price * pay + lit * np.broadcast_to(x["kwh_per_litre"], x["shape"])[..., None] \
        * power + n * upkeep * (1 - np.broadcast_to(x["saving"], x["shape"])[..., None]) \
        + n * (x["charger"] * annuity(np.broadcast_to(x["rate"], x["shape"]),
                                      CHARGER_LIFE))[..., None]
    diesel = running + np.broadcast_to(x["diesel_truck"], x["shape"])[..., None] * pay
    return {"diesel": diesel, "battery": battery, "running": running}


def run(trucks, due, last_year, available, cost: dict, choice: dict, life: int, start: int,
        end: int, plan=None) -> dict[str, np.ndarray]:
    """trucks and last_year: draws x mines. due: draws x mines x years from start, long enough for any
    first due date. available, and choice's rollout_years: draws x 1. plan: mines x years, share of the fleet that
    goes battery whatever the cost."""
    n, years = end - start + 1, range(start, end + 1)
    d_due = np.zeros((*trucks.shape, max(n + life + 1, due.shape[-1])))
    d_due[..., :due.shape[-1]] = due
    b_due = np.zeros_like(d_due)
    diesel, battery = trucks.copy(), np.zeros_like(trucks)
    full = choice["rollout_years"]
    out = {k: np.zeros((*trucks.shape, n)) for k in ("diesel", "battery", "due")}
    for i, y in enumerate(years):
        cd, cb, cr = (cost[k][..., i] for k in ("diesel", "battery", "running"))
        open_ = y <= last_year
        for z in (d_due, b_due):
            z *= open_[..., None]
        diesel, battery = diesel * open_, battery * open_
        falling, renew = d_due[..., i].copy(), b_due[..., i].copy()
        d_due[..., i] = b_due[..., i] = 0
        b_due[..., i + life] += renew
        can = open_ & (y >= available) & (last_year - y + 1 >= choice["min_years_left"])
        if plan is not None:
            left = np.minimum(plan[:, i] * trucks, diesel)
            planned = left.copy()
            first = np.minimum(falling, left)
            falling, left = falling - first, left - first
            d_due, _ = take(d_due, left)
        else:
            planned = np.zeros_like(diesel)
        z = np.clip((cb - cd) / (choice["spread"] * cd), -60, 60)
        wish = np.where(can, 1 / (1 + np.exp(z)), 0.0)
        since = y - available
        cap = np.where(can, 1 / (1 + np.exp(-8 * (since / full - 0.5))), 0.0)
        new = falling * np.minimum(wish, cap)
        early = np.where(can & (cb < cr) & (since >= full),
                         np.minimum(choice["early_share"] * trucks, d_due.sum(-1)), 0.0)
        d_due, _ = take(d_due, early)
        d_due[..., i + life] += falling - new
        moved = new + early + planned
        b_due[..., i + life] += moved
        diesel, battery = diesel - moved, battery + moved
        out["diesel"][..., i], out["battery"][..., i], out["due"][..., i] = diesel, battery, falling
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
