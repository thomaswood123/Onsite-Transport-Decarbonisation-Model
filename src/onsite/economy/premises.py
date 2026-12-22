"""Every other place of business: found on the map where possible, otherwise placed in the
right kind of mesh block. Home-based businesses are only ever counted by area."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

from onsite.economy.roads import xy
from onsite.sites.crosswalk import tokens

KIND_WORDS = {"university", "health", "hospital", "care", "centre", "center", "medical", "clinic",
              "campus", "extended", "school", "college", "aged", "australia", "services"}
SIZES = ["none", "1-4", "5-19", "20-199", "200+"]


def classify(places: pd.DataFrame, rules: dict) -> pd.DataFrame:
    """Adds ANZSIC division, and the tag it came from. Places that match nothing are dropped."""
    division = pd.Series(pd.NA, index=places.index, dtype="object")
    tag = division.copy()
    for col in rules["columns"]:
        known = {v: d for d, vals in rules[col].items() if d != "default" for v in vals}
        hit = places[col].map(known)
        if "default" in rules[col]:
            hit = hit.fillna(places[col].notna().map({True: rules[col]["default"], False: None}))
        new = division.isna() & hit.notna()
        division[new], tag[new] = hit[new], col + "=" + places[col][new].astype(str)
    out = places.assign(division=division, tag=tag)
    out = out[out.division.notna() & out.division.ne("none")]
    # An unnamed building or office says nothing about who is there.
    return out[~(out.division.eq("unknown") & out.name.isna() & out.operator.isna())]


def merge_repeats(p: pd.DataFrame, km: float) -> pd.DataFrame:
    """The same name twice within a short distance is one place, mapped as point and building."""
    p = p.sort_values("area_sqm", ascending=False).reset_index(drop=True)
    key = p.name.fillna(p.brand).str.lower().str.replace(r"[^a-z0-9]", "", regex=True)
    pairs = cKDTree(xy(p.lat, p.lon)).query_pairs(km, output_type="ndarray")
    same = pairs[(key.to_numpy()[pairs[:, 0]] == key.to_numpy()[pairs[:, 1]])
                 & key.notna().to_numpy()[pairs[:, 0]]]
    return p.drop(index=np.unique(same.max(axis=1))).reset_index(drop=True)


# First two ANZSIC digits at which each division starts.
DIVISIONS = {1: "A", 6: "B", 11: "C", 26: "D", 30: "E", 33: "F", 39: "G", 44: "H", 46: "I", 54: "J",
             62: "K", 66: "L", 69: "M", 72: "N", 75: "O", 80: "P", 84: "Q", 89: "R", 94: "S"}


def division_of(anzsic: str) -> str | None:
    if not str(anzsic)[:2].isdigit():
        return None
    return next((d for k, d in reversed(DIVISIONS.items()) if int(str(anzsic)[:2]) >= k), None)


def link_named(p: pd.DataFrame, named: pd.DataFrame, km: float, common: int) -> pd.Series:
    """Named site (Safeguard or pollutant inventory) that a mapped place belongs to, if one is
    nearby, in the same industry, and shares a distinctive word. Place names and words used by
    many sites do not count. Stops the same site being counted twice."""
    n = named[named.latitude.notna()].reset_index(drop=True)
    words = [tokens(f"{a} {b}") for a, b in zip(n.facility, n.responsible_emitter.fillna(""))]
    used = pd.Series([w for ws in words for w in ws]).value_counts()
    stop = set(used[used > common].index) | KIND_WORDS
    stop |= {w for area in p.sa2_name.dropna().unique() for w in tokens(area)}
    words = [{w for w in ws - stop if len(w) > 2} for ws in words]
    industry = [division_of(a) for a in n.anzsic]
    label = p.name.fillna("") + " " + p.operator.fillna("")
    d, i = cKDTree(xy(n.latitude, n.longitude)).query(
        xy(p.latitude, p.longitude), k=5, distance_upper_bound=km)
    out = []
    for text, division, dist, idx in zip(label, p.division, d, i):
        near = [j for j, x in zip(idx, dist)
                if np.isfinite(x) and division in (industry[j], "unknown")]
        mine = tokens(text) if near else set()
        out.append(next((n.site_id[j] for j in near if mine & words[j]), None))
    return pd.Series(out, index=p.index, dtype="object")


def business_counts(path: str | Path) -> pd.DataFrame:
    """ABS counts of businesses, June 2026, by SA2, division and employment size."""
    b = pd.read_excel(path, sheet_name="Table 1", header=None, skiprows=5)
    b.columns = ["division", "industry", "sa2_code", "sa2_name", *SIZES, "total"]
    b = b[b.sa2_code.notna() & b.division.str.fullmatch("[A-S]")]
    return b.assign(sa2_code=b.sa2_code.astype(float).astype(int).astype(str))


def coverage(found: pd.DataFrame, counts: pd.DataFrame, home_based: list[str]) -> pd.DataFrame:
    """By SA2 and division: found on the map, still to place, and home-based.

    ABS counts businesses, not premises, so a chain is one business with many premises. Where
    the map holds more than ABS, nothing is added. Branches of a brand are left out of the
    comparison. If some SA2s hold more than ABS and others less, the number added is cut so that
    each state and division still meets its ABS total.
    """
    f = found[found.division.ne("unknown")]
    f = f.groupby(["sa2_code", "division"]).agg(
        found=("division", "size"), branches=("brand", "count"))
    c = counts.set_index(["sa2_code", "division"]).drop(columns=["industry", "sa2_name"])
    c = c.join(f, how="outer").fillna(0).reset_index()
    small = c.division.isin(home_based)
    farm = c.division.eq("A")
    c["home_based"] = c["none"].where(~farm, 0) + c["1-4"].where(small, 0)
    c["with_premises"] = c.total - c.home_based
    # Largest first: a mapped place is more likely to be one of the bigger businesses.
    left = (c.found - c.branches).astype(float)
    for s in SIZES[::-1]:
        n = c[s].astype(float)
        if s == "none":
            n = n.where(farm, 0)
        elif s == "1-4":
            n = n.where(~small, 0)
        c[f"to_place_{s}"] = (n - left).clip(lower=0)
        left = (left - n).clip(lower=0)
    cols = [f"to_place_{s}" for s in SIZES]
    area = [c.sa2_code.str[0], c.division]
    short = c[cols].sum(axis=1).groupby(area).transform("sum")
    room = (c.with_premises - c.found + c.branches).groupby(area).transform("sum").clip(lower=0)
    c[cols] = c[cols].mul((room / short.where(short > 0)).clip(upper=1).fillna(0), axis=0)
    return c


def place(cov: pd.DataFrame, blocks: pd.DataFrame, rules: dict, seed: int = 1) -> pd.DataFrame:
    """Businesses not on the map, counted by mesh block. Each goes to a mesh block of the
    preferred type in its SA2, chosen at random in proportion to area. The positions are
    statistical: they do not say which business is there."""
    rng = np.random.default_rng(seed)
    pools = {k: (g.mb_code.to_numpy(), g.area_sqkm.to_numpy(float))
             for k, g in blocks[blocks.area_sqkm > 0].groupby(["sa2_code", "mb_category"])}
    rows = []
    cov = cov.sort_values(["division", "sa2_code"])
    # Rounded so that each division keeps its total.
    whole = {s: cov.groupby("division")[f"to_place_{s}"].cumsum().round().groupby(cov.division)
             .diff().fillna(cov[f"to_place_{s}"].round()).astype(int).to_dict() for s in SIZES}
    for i, r in zip(cov.index, cov.to_dict("records")):
        sa2, division = r["sa2_code"], r["division"]
        need = {s: whole[s][i] for s in SIZES}
        prefer = rules["placement"].get(division, rules["placement"]["default"])
        cat = next((c for c in prefer if (sa2, c) in pools), None)
        for s, n in need.items():
            if not n:
                continue
            if cat is None:
                rows.append((sa2, division, s, "", "", n))
                continue
            code, area = pools[sa2, cat]
            hit = rng.multinomial(n, area / area.sum())
            rows += [(sa2, division, s, cat, code[j], hit[j])
                     for j in np.flatnonzero(hit)]
    return pd.DataFrame(rows, columns=["sa2_code", "division", "employees", "mb_category",
                                       "mb_code", "businesses"])
