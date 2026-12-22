"""When each site shuts. Known end dates come first. Where they leave more coal than the market is
expected to take, further mines close. Where they leave less, some mines are extended, as consents often
are. Both are picked at random, because nobody has said which. One random draw is one possible future; the
share of draws in which a site is open is the chance that it still runs."""
from __future__ import annotations

import numpy as np
import pandas as pd


def tri(low, mid, high, u):
    """Triangle draw on arrays. A range of no width gives the middle."""
    width = np.maximum(high - low, 1e-12)
    cut = (mid - low) / width
    return np.where(u < cut, low + np.sqrt(np.maximum(0, u * width * (mid - low))),
                    high - np.sqrt(np.maximum(0, (1 - u) * width * (high - mid))))


def table(master: pd.DataFrame, cfg: dict, years_left: dict, mineral: dict, start: int) -> pd.DataFrame:
    """Every mine and coal power station: kind, last year (low, middle, high) and size. Sites not listed
    here have no end date and stay open."""
    names = set(master.facility)
    if lost := ({*cfg["known"], *cfg["power_stations"]} - names):
        raise ValueError(f"closures.yaml names not in the site list: {lost}")
    rows = []
    for r in master.itertuples():
        code = str(r.anzsic).lstrip("0")
        if r.facility in cfg["power_stations"]:
            kind, life = "power", None
        elif code[:1] == "6":
            kind = "thermal" if any(w in r.facility for w in cfg["thermal"]) else "metallurgical"
            life = years_left["coal"]
        elif code[:1] == "8":
            kind = next((k for k, words in mineral.items() if any(w in r.facility for w in words)),
                        "iron" if code == "801" or code == "80" and r.state == "WA" else "other")
            life = years_left[kind]
        else:
            continue
        known = cfg["known"].get(r.facility)
        if kind == "power":
            known = [cfg["power_stations"][r.facility]] * 3
        bound = cfg["queensland_coal_by_2050"] if code[:1] == "6" and r.state == "QLD" else None
        low, mid, high = known or bound or [start + v for v in life]
        rows.append({"site_id": r.site_id, "facility": r.facility, "kind": kind, "known": known is not None,
                     "low": low, "mid": mid, "high": high,
                     "size": 0.0 if np.isnan(r.diesel_ml) else r.diesel_ml})
    return pd.DataFrame(rows)


def output(cfg: dict, kind: str, years: np.ndarray, u: np.ndarray | None, path: str = "central") -> np.ndarray:
    """Coal output against the first year, draws x years. u near 0 is a fast decline, near 1 a slow one."""
    c = cfg["coal_output"]
    slow, mid, fast = (np.interp(years, c["years"], c[kind][k]) for k in ("slow", "central", "fast"))
    if u is None:
        return {"slow": slow, "central": mid, "fast": fast}[path][None]
    return np.where(u < 0.5, fast + (mid - fast) * 2 * u, mid + (slow - mid) * (2 * u - 1))


def last_years(t: pd.DataFrame, cfg: dict, n: int, rng: np.random.Generator, start: int,
               u: np.ndarray | None = None, path: str = "central") -> np.ndarray:
    """Last year open, draws x sites. path "dates" uses only the end dates, and "steady" keeps every coal
    mine and coal power station open."""
    lo, mid, hi = (t[k].to_numpy(float)[None] for k in ("low", "mid", "high"))
    out = np.round(tri(lo, mid, hi, rng.random((n, len(t)))))
    order = rng.random((n, len(t)))
    if path == "dates":
        return out
    if path == "steady":
        return np.where(t.kind.isin(["thermal", "metallurgical", "power"]).to_numpy(), 9999.0, out)
    years = np.arange(start, cfg["until"] + 1)
    for kind in ("thermal", "metallurgical"):
        at = np.flatnonzero(t.kind.eq(kind) & t["size"].gt(0))
        if not len(at):
            continue
        size = t["size"].to_numpy()[at]
        allowed = np.broadcast_to(output(cfg, kind, years, u, path) * size.sum(), (n, len(years)))
        free = (t.high > t.low).to_numpy()[at]          # one firm date means the owner has decided
        pick = np.argsort(order[:, at], 1)
        end, w = np.take_along_axis(out[:, at], pick, 1), size[pick]
        for j, y in enumerate(years):
            live = np.where(end >= y, w, 0.0)
            short = allowed[:, j:j + 1] - live.sum(1, keepdims=True)
            could = np.where((end == y - 1) & (j > 0) & free[pick], w, 0.0)
            end = np.where((could > 0) & (np.cumsum(could, 1) - could / 2 <= short), y, end)
            live = np.where(end >= y, w, 0.0)
            extra = live.sum(1, keepdims=True) - allowed[:, j:j + 1]
            shut = (live > 0) & (np.cumsum(live, 1) - live / 2 <= extra)
            end = np.where(shut, y - 1, end)
        back = np.empty_like(end)
        np.put_along_axis(back, pick, end, 1)
        out[:, at] = back
    return out


def open_share(last: np.ndarray, years: np.ndarray) -> np.ndarray:
    """Chance that each site is still open, sites x years."""
    return (last[..., None] >= years).mean(0)
