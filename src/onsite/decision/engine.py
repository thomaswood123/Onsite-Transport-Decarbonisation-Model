"""Which truck replaces each one that falls due, year by year.

1. A truck is replaced when it reaches the end of its life, or early if a new battery truck costs less
   in full than just running the old one.
2. Battery trucks must be on sale, suit the haul, and have enough mine life left to pay back.
3. Buyers compare yearly costs. Near-equal costs split the choice; a clear winner takes most of it.
4. A rollout limit follows an S-curve from the year battery trucks go on sale.
Work is held at today's level, and counted in diesel trucks replaced."""
from __future__ import annotations

import math

import pandas as pd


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


def share(battery: float, diesel: float, spread: float) -> float:
    """Share of buyers choosing battery."""
    z = (battery - diesel) / (spread * diesel)
    return 1 / (1 + math.exp(max(-60.0, min(60.0, z))))


def limit(years: float, full: float) -> float:
    """Largest battery share of purchases this many years after going on sale. Half way at half time,
    98% at full time."""
    return 0.0 if years < 0 else 1 / (1 + math.exp(-8 * (years / full - 0.5)))


def run(p: dict, truck, price, fuel, carbon, choice: dict, start: int, end: int) -> pd.DataFrame:
    """p: trucks, due, last_year, available, suitable (share of work a battery truck can do)."""
    due = due_dates(p["due"], p["trucks"])
    diesel_due = dict(due)
    battery_due: dict[int, float] = {}
    diesel, battery = p["trucks"], 0.0
    limit_to = p["trucks"] * p["suitable"]
    rows = []
    for y in range(start, end + 1):
        d, b = truck.diesel(y, fuel, carbon), truck.battery(price(y), p["last_year"] - y + 1)
        cost_d, cost_b = sum(d.values()), sum(b.values())
        running = sum(truck.diesel(y, fuel, carbon, capital=False).values())
        open_ = y <= p["last_year"]
        if not open_:
            diesel, battery, diesel_due, battery_due = 0.0, 0.0, {}, {}
        falling = diesel_due.pop(y, 0.0)
        renew = battery_due.pop(y, 0.0)      # a battery site has its chargers, so it stays battery
        if renew:
            battery_due[y + truck.life] = battery_due.get(y + truck.life, 0.0) + renew
        can = open_ and y >= p["available"] and p["last_year"] - y + 1 >= choice["min_years_left"]
        wish = share(cost_b, cost_d, choice["spread"]) if can else 0.0
        since = y - p["available"]
        cap = limit(since, choice["rollout_years"]) if can and falling > 0 else 0.0
        new = min(falling * min(wish, cap), max(0.0, limit_to - battery))
        early = 0.0
        if can and cost_b < running and since >= choice["rollout_years"]:
            early = min(choice["early_share"] * p["trucks"], sum(diesel_due.values()),
                        max(0.0, limit_to - battery - new))
            left = early
            for k in sorted(diesel_due):     # oldest trucks go first
                take = min(diesel_due[k], left)
                diesel_due[k] -= take
                left -= take
        if falling and open_:
            k = y + truck.life
            diesel_due[k] = diesel_due.get(k, 0.0) + falling - new
        if new + early > 0:
            k = y + truck.life
            battery_due[k] = battery_due.get(k, 0.0) + new + early
        diesel, battery = diesel - new - early, battery + new + early
        rows.append({"year": y, "diesel_trucks": diesel, "battery_work": battery,
                     "battery_trucks": battery * (1 + truck.extra), "due": falling, "wish": wish,
                     "limit": cap, "early": early, "cost_diesel": cost_d, "cost_battery": cost_b,
                     "running_diesel": running, "diesel_ml": diesel * truck.litres / 1e6,
                     "power_gwh": battery * truck.kwh / 1e6})
    out = pd.DataFrame(rows)
    out["battery_share"] = (out.battery_work / (out.battery_work + out.diesel_trucks)).fillna(0.0)
    return out
