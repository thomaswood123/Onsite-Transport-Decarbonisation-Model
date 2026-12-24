"""Yearly choice between diesel, fixed charging, battery swap, plug-in hybrid and hydrogen, on arrays of
draws x groups x years.

Each year some vehicles reach the end of their time in a fleet, and growth adds more. Those purchases
are split by yearly cost. Each option can only take work it suits, and no more than supply allows, along
an S-curve. Buyers held back by supply take their next best option. A
purchase rule can set a floor."""
from __future__ import annotations

import numpy as np

ELECTRIC = ("battery", "swap")          # two ways to run the same kind of truck


def s_curve(years, full):
    """Largest share of purchases this many years after going on sale."""
    return np.where(years < 0, 0.0, 1 / (1 + np.exp(np.minimum(60, -8 * (years / full - 0.5)))))


def weigh(cost: dict, can: dict, spread: float) -> dict:
    """Pull of each option against diesel, which is 1. Battery and swap are first compared with each
    other and then stand as one option, so that two near copies do not win twice the buyers."""
    d = cost["diesel"]

    def pull(c, s):
        return np.exp(np.clip(-(c - d) / (s * d), -60, 60))
    out = {k: np.where(can[k], pull(cost[k], spread), 0.0) for k in cost
           if k != "diesel" and k not in ELECTRIC}
    pair = [k for k in ELECTRIC if k in cost]
    if not pair:
        return out
    if len(pair) == 1:
        return out | {pair[0]: np.where(can[pair[0]], pull(cost[pair[0]], spread), 0.0)}
    a, b = (np.broadcast_to(can[k], np.broadcast_shapes(np.shape(can[k]), np.shape(d))) for k in pair)
    z = np.clip((cost[pair[0]] - cost[pair[1]]) / (spread / 2 * d), -60, 60)
    first = np.where(a & b, 1 / (1 + np.exp(z)), a.astype(float))
    both = first * cost[pair[0]] + (1 - first) * cost[pair[1]]
    w = np.where(a | b, pull(both, spread), 0.0)
    return out | {pair[0]: w * first, pair[1]: w * (1 - first)}


def fill(w: dict, limits: dict) -> dict:
    """Shares in line with the pull of each option, none above its limit."""
    share = {k: np.zeros(np.broadcast_shapes(*(np.shape(v) for v in w.values()))) for k in w}
    left, live = 1.0, {k: np.ones_like(share[k], bool) for k in w}
    for _ in range(len(w)):
        total = 1 + sum(np.where(live[k], w[k], 0.0) for k in w)
        want = {k: np.where(live[k], left * w[k] / total, share[k]) for k in w}
        full = {k: live[k] & (want[k] > limits[k]) for k in w}
        share = {k: np.where(full[k], limits[k], want[k]) for k in w}
        if not any(v.any() for v in full.values()):
            break
        live = {k: live[k] & ~full[k] for k in w}
        left = 1 - sum(np.where(live[k], 0.0, share[k]) for k in w)
        left = np.maximum(left, 0.0)
    over = np.maximum(1.0, sum(share.values()))
    return {k: v / over for k, v in share.items()}


def at_least(shares: dict, floor) -> dict:
    """Lift purchases with no tailpipe emissions to a floor. Fixed charging fills the gap, and diesel and
    hybrids give way in proportion."""
    clean = sum(shares[k] for k in ("battery", "swap", "hydrogen") if k in shares)
    gap = np.maximum(0.0, floor - clean)
    left = 1 - gap / np.maximum(1 - clean, 1e-12)
    out = {k: v * left if k in ("diesel", "hybrid") else v for k, v in shares.items()}
    return out | {"battery": shares["battery"] + gap}


def split(cost: dict, suits: dict, limits: dict, spread: float) -> dict:
    """Share of purchases by option. suits is the share of the work each option can do. The hardest
    work is hard for every option, so the work is cut into slices with their own list of options."""
    names = [k for k in cost if k != "diesel"]
    s = np.stack(np.broadcast_arrays(*(suits[k] for k in names)))
    edge = np.concatenate([np.zeros_like(s[:1]), np.sort(s, 0)])
    out = {k: 0.0 for k in names}
    for j in range(len(names)):
        width = edge[j + 1] - edge[j]
        if not width.any():
            continue
        can = {k: s[i] >= edge[j + 1] - 1e-12 for i, k in enumerate(names)}
        got = fill(weigh(cost, can, spread), limits)
        out = {k: out[k] + width * got[k] for k in names}
    return out | {"diesel": 1 - sum(out.values())}


def roll(now: np.ndarray, turnover: np.ndarray, size: np.ndarray, shares: dict) -> dict:
    """Stock by option, as a share of today's fleet. now: groups, share already electric.
    turnover: groups, years. size: groups x years, or draws x groups x
    years, fleet against today. shares: draws x groups x years.
    Today's fleet is spread evenly by age. Where work shrinks faster than vehicles wear out, the spare
    ones leave in proportion."""
    draws, groups, years = shares["battery"].shape
    size = size if size.ndim == 3 else size[None]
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
    out["leaving"] = {k: np.zeros((draws, groups, years)) for k in names}      # sold on or scrapped
    at = np.arange(groups)
    for y in range(years):
        if y:
            for k in names:
                out["leaving"][k][..., y] = due[k][..., y]
            stock = {k: stock[k] - due[k][..., y] for k in names}
            kept = sum(stock.values())
            f = np.minimum(1.0, size[..., y] / np.maximum(kept, 1e-12))
            shrink = np.flatnonzero((f < 1 - 1e-12).any(0))
            for k in names if len(shrink) else ():
                stock[k] = stock[k] * f
                due[k][:, shrink, y + 1:] *= f[:, shrink, None]
            need = np.maximum(0, size[..., y] - kept)
        else:
            need = np.zeros((draws, groups))
        for k in names:
            new = need * shares[k][..., y]
            stock[k] = stock[k] + new
            due[k][:, at, np.minimum(y + turnover.astype(int), years + longest)] += new
            out[k][..., y] = stock[k]
        out["bought"][..., y] = need
    total = np.maximum(sum(out[k] for k in names), 1e-12)
    out["electric_share"] = 1 - (out["diesel"] + out.get("hybrid", 0.0)) / total
    return out
