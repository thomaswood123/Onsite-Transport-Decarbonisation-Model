"""Yearly choice between diesel, battery and hydrogen for groups of vehicles, on arrays of
draws x groups x years.

Each year some vehicles reach the end of their time in a fleet, and growth adds more. Those purchases
are split by yearly cost. Battery and hydrogen can only take work they suit, and no more than supply
allows, along the same S-curve as the haul truck engine. A purchase rule can set a floor."""
from __future__ import annotations

import numpy as np


def s_curve(years, full):
    """Largest share of purchases this many years after going on sale."""
    return np.where(years < 0, 0.0, 1 / (1 + np.exp(-8 * (years / full - 0.5))))


def split(cost: dict, suits: dict, limits: dict, spread: float, floor=0.0) -> dict:
    """Share of purchases by option. Near-equal costs split the choice."""
    d = cost["diesel"]
    w = {k: np.exp(np.clip(-(c - d) / (spread * d), -60, 60)) for k, c in cost.items()}
    total = sum(w.values())
    out = {k: suits[k] * np.minimum(w[k] / total, limits[k]) for k in cost if k != "diesel"}
    out["battery"] = np.maximum(out["battery"], floor)
    over = np.maximum(1.0, sum(out.values()))
    out = {k: v / over for k, v in out.items()}
    return out | {"diesel": 1 - sum(out.values())}


def roll(now: np.ndarray, turnover: np.ndarray, size: np.ndarray, shares: dict) -> dict:
    """Stock by option, as a share of today's fleet. now: groups, share already electric.
    turnover: groups, years. size: groups x years, fleet against today. shares: draws x groups x years.
    Today's fleet is spread evenly by age."""
    draws, groups, years = shares["battery"].shape
    names = list(shares)
    longest = int(turnover.max())
    due = {k: np.zeros((draws, groups, years + longest + 1)) for k in names}
    stock = {k: np.zeros((draws, groups)) for k in names}
    first = {"battery": now, "diesel": 1 - now}
    for g in range(groups):
        life = int(turnover[g])
        for k, v in first.items():
            due[k][:, g, 1:life + 1] = v[g] / life
    for k, v in first.items():
        stock[k] += v
    out = {k: np.zeros((draws, groups, years)) for k in names}
    out["bought"] = np.zeros((draws, groups, years))
    at = np.arange(groups)
    for y in range(years):
        gone = {k: due[k][..., y].copy() for k in names}
        need = np.maximum(0, size[None, :, y] - sum(stock[k] - gone[k] for k in names)) \
            if y else np.zeros((draws, groups))
        for k in names:
            new = need * shares[k][..., y]
            stock[k] = stock[k] - (gone[k] if y else 0) + new
            due[k][:, at, np.minimum(y + turnover.astype(int), years + longest)] += new
            out[k][..., y] = stock[k]
        out["bought"][..., y] = need
    return out
