"""Turns a policy run into yearly paths that the vehicle and mine steps both read."""
from __future__ import annotations

import copy

import numpy as np


def along(points: dict, years: np.ndarray) -> np.ndarray:
    """A yearly path through the given years, flat before the first and after the last."""
    at = sorted(points)
    return np.interp(years, at, [points[y] for y in at])


def credit_kept(run: dict, years: np.ndarray, move: str = "large_haul") -> np.ndarray:
    """Share of the fuel tax credit still paid each year. credit_end: {from, to, except}."""
    e = run.get("credit_end")
    if not e or move in e.get("except", ()):
        return np.ones(len(years))
    return along({e["from"] - 1: 1.0, e["to"]: 0.0}, years)


def blend(run: dict, years: np.ndarray) -> np.ndarray:
    """Share of renewable diesel that every litre of diesel must hold."""
    m = run.get("mandate")
    if not m:
        return np.zeros(len(years))
    if "path" in m:
        return along(m["path"], years) * (years >= min(m["path"]))
    return m["share"] * np.clip((years - m["from"] + 1) / (m["to"] - m["from"] + 1), 0, 1)


def least_electric(run: dict, rules: dict, moves, years: np.ndarray) -> np.ndarray:
    """Least share of purchases with no tailpipe emissions, moves x years: rules in force today, and any
    sales standard the run adds."""
    extra = run.get("standards", {})
    zero = np.zeros(len(years))
    return np.array([np.maximum(along(rules[m], years) if m in rules else zero,
                                along(extra[m], years) * (years >= min(extra[m])) if m in extra else zero)
                     for m in moves])


def ladder(steps: list[dict]) -> dict[str, dict]:
    """Runs that each add one step to the one before. Later settings replace earlier ones; standards join."""
    out, so_far = {}, {}
    for q in steps:
        new = {k: v for k, v in q.items() if k not in ("key", "name", "why")}
        standards = so_far.get("standards", {}) | new.get("standards", {})
        so_far = so_far | new | ({"standards": standards} if standards else {})
        out[q["key"]] = {"name": q["name"], **so_far}
    return out


def later(run: dict, years: int) -> dict:
    """The same run with every new rule starting a number of years later."""
    out = copy.deepcopy(run)
    for m, points in out.get("standards", {}).items():
        out["standards"][m] = {y + years: v for y, v in points.items()}
    if "credit_end" in out:
        out["credit_end"] |= {k: out["credit_end"][k] + years for k in ("from", "to")}
    if "mine_rule" in out:
        out["mine_rule"] = {k: y + years for k, y in out["mine_rule"].items()}
    if "fixed_electric" in out:
        out["fixed_electric"] = {y + years: v for y, v in out["fixed_electric"].items()}
    if "path" in out.get("mandate", {}):
        out["mandate"]["path"] = {y + years: v for y, v in out["mandate"]["path"].items()}
    return out


def put_back(register: dict, changes: list[dict]) -> dict:
    """A copy of the assumptions with earlier values put back. changes: assumption name to the keys changed."""
    out = copy.deepcopy(register)

    def merge(a, b):
        for k, v in b.items():
            if isinstance(v, dict) and isinstance(a.get(k), dict) and not all(isinstance(q, int) for q in v):
                merge(a[k], v)
            else:
                a[k] = v
    for change in changes:
        for name, values in change.items():
            merge(out[name]["value"], values)
    return out
