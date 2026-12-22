"""Turn site diesel into vehicles at sites outside the tested open-cut rule.

Results are indicative: low, central and high counts by machine type, with the method used.
"""
from __future__ import annotations

import math
import re

import pandas as pd

UG_WORDS = re.compile(r"undergr|longwall", re.IGNORECASE)
SURFACE_WORDS = re.compile(r"open.?cut|open.?pit", re.IGNORECASE)


def site_class(r, rules: dict) -> str:
    """surface, quarry, underground, underground_coal, mixed, a mix name, or none."""
    for name, facilities in rules["sites"].items():
        if r.facility in facilities:
            return name
    code = str(r.anzsic)
    mine = code[:2] in ("06", "08")
    if mine:
        text = r.main_activities or ""
        ug = r.facility in rules["underground_mines"] or r.mine_type == "underground_or_mixed" \
            or (UG_WORDS.search(text) and not SURFACE_WORDS.search(text))
        if r.facility in rules["mixed_mines"]:
            return "mixed"
        if ug:
            return "underground_coal" if code.startswith("06") else "underground"
    if code[:2] == "52" and re.search(rules["container_ports"], r.facility, re.IGNORECASE):
        return "container_port"
    keys = [k for k in rules["classes"] if k != "default" and code.startswith(k)]
    return rules["classes"][max(keys, key=len)] if keys else rules["classes"]["default"]


class TruckCurve:
    """ML of site diesel per haul truck, by site size."""

    def __init__(self, rules: dict, large_ml: float, rule: dict):
        s, b = rules["truck_curve"]["small"], rules["truck_curve"]["large"]
        self.ml0, self.k0 = s["ml"], s["ml"] / s["trucks"]
        k1 = large_ml / b["trucks"]
        self.power = math.log(k1 / self.k0) / math.log(large_ml / self.ml0)
        self.rule = rule

    def per_truck(self, ml: float) -> float:
        return min(self.rule["central"], self.k0 * (ml / self.ml0) ** self.power)

    def trucks(self, low: float, ml: float, high: float) -> tuple:
        if ml <= 0:
            return 0.0, 0.0, 0.0
        # Low: large trucks worked hard. High: small trucks with the least fuel seen per truck.
        spread = self.rule["low"] / self.rule["central"]
        return low / self.rule["high"], ml / self.per_truck(ml), \
            high / (self.per_truck(high) * spread)


def surface(d: tuple, curve: TruckCurve, support: dict, spread: float) -> dict:
    lo, mid, hi = curve.trucks(*d)
    out = {"haul_trucks": (lo, mid, hi)}
    for k, ratio in support.items():
        out[k] = (lo * ratio * (1 - spread), mid * ratio, hi * ratio * (1 + spread))
    return out


def underground(d: tuple, ref: dict, spread: float) -> dict:
    """ref: units per ML of diesel at the reference mine."""
    lo, mid, hi = d
    return {k: (lo * v / spread, mid * v, hi * v * spread) for k, v in ref.items()}


def mix(d: tuple, m: dict) -> dict:
    lo, mid, hi = d
    s = m["spread"]
    return {k: tuple(x * v["share"] * 1000 / kl for x, kl in
                     ((lo, v["kl"] * s), (mid, v["kl"]), (hi, v["kl"] / s)))
            for k, v in m["machines"].items()}


def add(a: dict, b: dict) -> dict:
    zero = (0.0, 0.0, 0.0)
    return {k: tuple(x + y for x, y in zip(a.get(k, zero), b.get(k, zero)))
            for k in {**a, **b}}


def estimate(sites: pd.DataFrame, rules: dict, rule: dict, tarrawonga_ml: float,
             tanami_ml: float, tanami: dict) -> pd.DataFrame:
    """One row per site and type. `sites` needs facility, anzsic, mine_type, main_activities and
    diesel_ml with its low and high."""
    curve = TruckCurve(rules, tarrawonga_ml, rule)
    ref = {k: n / tanami_ml for k, n in tanami.items()}
    s = sites.assign(site_class=[site_class(r, rules) for r in sites.itertuples()])
    coal = s[s.site_class.eq("underground_coal")].diesel_ml.median()
    uc, spread = rules["underground_coal"], rules["support_spread"]
    rows = []
    for r in s.itertuples():
        d = (r.diesel_ml_low, r.diesel_ml, r.diesel_ml_high)
        c = r.site_class
        if c == "none" or not r.diesel_ml > 0:
            continue
        if c == "surface":
            v = surface(d, curve, rules["surface_support"], spread)
        elif c == "quarry":
            v = surface(d, curve, rules["quarry_support"], spread)
        elif c == "underground":
            v = underground(d, ref, rules["underground"]["spread"])
            if r.facility in rules["block_caves"]:
                v.pop("ug_trucks")
        elif c == "mixed":  # half the diesel to each, for want of anything better
            h = tuple(x / 2 for x in d)
            v = add(surface(h, curve, rules["surface_support"], spread),
                    underground(h, ref, rules["underground"]["spread"]))
        elif c == "underground_coal":
            n = min(uc["high"], max(uc["low"], uc["vehicles"] * r.diesel_ml / coal))
            v = {"ug_coal": (uc["low"], n, uc["high"])}
        else:
            v = mix(d, rules["mixes"][c])
        # A site that burns diesel in machines has at least one.
        lead = max(v, key=lambda k: v[k][1])
        for k, (lo, mid, hi) in v.items():
            mid = max(1, round(mid)) if k == lead else round(mid)
            if round(hi) or mid:
                rows.append((r.site_id, r.facility, k, min(round(lo), mid), mid,
                             max(round(hi), mid), c))
    return pd.DataFrame(rows, columns=["site_id", "facility", "type", "low", "central", "high",
                                       "site_class"]), s[["site_id", "site_class"]]


LEVELS = {"whole_fleet": "A stated", "planned_fleet": "B planning document",
          "company_fleet": "A company fleet", "derived": "A derived"}


def apply_counts(est: pd.DataFrame, ev: pd.DataFrame, ids: dict, margin: dict) -> pd.DataFrame:
    """Put published counts in place of estimates. Partial counts act as a floor."""
    e = est.assign(level="E indicative").set_index(["site_id", "type"])
    cls = est.drop_duplicates("site_id").set_index("site_id").site_class
    for r in ev.itertuples():
        key = (ids[r.facility], r.type)
        if r.basis == "at_least":
            old = e.loc[key] if key in e.index else None
            v = [r.count] * 3 if old is None else [max(r.count, old[c]) for c in
                                                   ("low", "central", "high")]
            level = "A stated minimum" if old is None or old.central < r.count \
                else "E indicative, stated minimum"
        else:
            m = margin.get(r.basis, margin["whole_fleet"])
            v = [round(r.count * (1 - m)), r.count, round(r.count * (1 + m))]
            level = LEVELS[r.basis]
        e.loc[key, ["facility", "low", "central", "high", "site_class", "level"]] = [
            r.facility, *v, cls.get(key[0], "published"), level]
    return e.reset_index()
