"""Overture Maps places: read, classify and add to the OpenStreetMap premises.

Phone numbers, emails, web and social media links are never read."""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.compute as pc
import pyarrow.parquet as pq
import shapely
from scipy.spatial import cKDTree

from onsite.economy.roads import xy
from onsite.sites.crosswalk import tokens

WANTED = ["id", "geometry", "names", "brand", "addresses", "taxonomy", "categories",
          "basic_category", "confidence", "operating_status", "sources"]


def _get(value, *keys):
    """Walks nested records, taking the first item of any list. None when a step is missing."""
    for k in keys:
        if isinstance(value, list | np.ndarray):
            value = value[0] if len(value) else None
        value = value.get(k) if isinstance(value, dict) else None
    return value


def find(folder: Path) -> Path:
    files = sorted(folder.glob("*.parquet"))
    if len(files) != 1:
        raise FileNotFoundError(f"Expected one Overture .parquet file in {folder}, "
                                f"found {len(files)}")
    return files[0]


def read(path: Path) -> pd.DataFrame:
    """One row per place in Australia. Handles files from before and after the September 2026
    release, which replaced categories with taxonomy."""
    f = pq.ParquetFile(path)
    cols = [c for c in WANTED if c in f.schema_arrow.names]
    if not {"taxonomy", "categories"} & set(cols):
        raise ValueError("No category field found. Was this downloaded with --type=place?")
    parts = []
    for batch in f.iter_batches(100_000, columns=cols):
        d = batch.to_pydict()
        n = len(d["id"])
        blank = [None] * n
        pt = shapely.from_wkb(np.array(pc.cast(batch["geometry"], "binary").to_pylist(),
                                       dtype=object))
        path_ = [list(_get(t, "hierarchy") or [c for c in [_get(k, "primary")] if c])
                 for t, k in zip(d.get("taxonomy", blank), d.get("categories", blank))]
        parts.append(pd.DataFrame({
            "overture_id": d["id"], "longitude": shapely.get_x(pt), "latitude": shapely.get_y(pt),
            "name": [_get(v, "primary") for v in d["names"]],
            "brand": [_get(v, "names", "primary") for v in d.get("brand", blank)],
            "country": [_get(v, "country") for v in d.get("addresses", blank)],
            "category": [p[-1] if p else None for p in path_],
            "path": [">".join(p) for p in path_],
            "basic_category": d.get("basic_category", blank),
            "confidence": pd.array(d.get("confidence", blank), dtype="Float64"),
            "status": d.get("operating_status", blank),
            "source": [_get(v, "dataset") for v in d.get("sources", blank)]}))
    out = pd.concat(parts, ignore_index=True)
    return out[out.country.isna() | out.country.eq("AU")].reset_index(drop=True)


def usable(p: pd.DataFrame, min_confidence: float) -> pd.DataFrame:
    """Drops closed, unnamed and doubtful places. No score given counts as doubtful."""
    keep = (p.confidence.fillna(0) >= min_confidence) & ~p.status.eq("permanently_closed")
    return p[keep.astype(bool) & p.name.notna()].reset_index(drop=True)


def classify(p: pd.DataFrame, rules: dict) -> pd.DataFrame:
    """Adds the ANZSIC division and what decided it: category, words, top, or nothing."""
    known = {c: d for d, cs in rules["categories"].items() for c in cs}
    words = [(d, set(ws)) for d, ws in rules["words"]]

    def one(path: str) -> tuple[str, str]:
        steps = [s for s in path.split(">") if s]
        for s in reversed(steps):
            if s in known:
                return known[s], "category"
            hit = next((d for d, ws in words if ws & set(s.split("_"))), None)
            if hit:
                return hit, "words"
        if steps and steps[0] in rules["top"]:
            return rules["top"][steps[0]], "top"
        return "unknown", "nothing"

    table = {k: one(k) for k in p.path.unique()}
    return p.assign(division=[table[k][0] for k in p.path], rule=[table[k][1] for k in p.path])


def _key(name: pd.Series) -> np.ndarray:
    return name.fillna("").str.lower().str.replace(r"[^a-z0-9]", "", regex=True).to_numpy()


def match(p: pd.DataFrame, osm: pd.DataFrame, same_name_km: float, similar_km: float) -> pd.Series:
    """The OpenStreetMap place each Overture place repeats, if any. Either the same name within
    same_name_km, or most of the words shared within similar_km. Nearest wins."""
    label = osm.name.fillna(osm.brand)
    here, there = xy(p.latitude, p.longitude), xy(osm.latitude, osm.longitude)
    ids = osm.site_id.to_numpy()
    # Same name: joined on the name, so crowded city blocks cannot hide the right one.
    a = pd.DataFrame({"key": _key(p.name), "n": np.arange(len(p))})
    b = pd.DataFrame({"key": _key(label), "j": np.arange(len(osm))})
    m = a[a.key.ne("")].merge(b, on="key")
    m["km"] = np.linalg.norm(here[m.n] - there[m.j], axis=1)
    m = m[m.km <= same_name_km].sort_values("km").drop_duplicates("n")
    out = np.full(len(p), None, dtype=object)
    out[m.n] = ids[m.j]
    # Similar name, for the rest.
    theirs = label.fillna("").map(tokens).to_numpy()
    rest = np.flatnonzero(pd.isna(out))
    near = cKDTree(there).query_ball_point(here[rest], similar_km)
    names = p.name.to_numpy()
    for n, js in zip(rest, near):
        words = tokens(names[n]) if js else set()
        hits = [j for j in js if len(words & theirs[j]) >= max(
            1, 0.6 * min(len(words), len(theirs[j])))]
        if hits:
            out[n] = ids[min(hits, key=lambda j: np.linalg.norm(here[n] - there[j]))]
    return pd.Series(out, index=p.index, dtype="object")


def repeats(p: pd.DataFrame, km: float) -> pd.DataFrame:
    """Keeps the most certain of several Overture entries with one name in one spot."""
    p = p.sort_values("confidence", ascending=False, kind="stable").reset_index(drop=True)
    pairs = cKDTree(xy(p.latitude, p.longitude)).query_pairs(km, output_type="ndarray")
    k = _key(p.name)
    same = pairs[(k[pairs[:, 0]] == k[pairs[:, 1]]) & (k[pairs[:, 0]] != "")]
    return p.drop(index=np.unique(same.max(axis=1))).reset_index(drop=True)


def likely_home(p: pd.DataFrame, others: pd.DataFrame, home_based: list[str],
                km: float) -> pd.Series:
    """Trades, drivers, consultants and similar with no shop, cafe, factory or the like close by.
    The address is probably someone's home, so the business is counted by area and not listed."""
    anchors = pd.concat([x.loc[~x.division.isin([*home_based, "unknown"]),
                               ["latitude", "longitude"]] for x in (p, others)])
    small = p.division.isin(home_based) & p.brand.isna()
    if anchors.empty:
        return small
    near = cKDTree(xy(anchors.latitude, anchors.longitude)).query(xy(p.latitude, p.longitude))[0]
    return small & (near > km)


def combine(osm: pd.DataFrame, p: pd.DataFrame) -> pd.DataFrame:
    """OpenStreetMap premises plus the Overture ones it lacks. Where a matched OpenStreetMap place
    has no clear industry, Overture's is used."""
    got = p[p.osm_match.notna() & p.division.ne("unknown")].drop_duplicates("osm_match") \
        .set_index("osm_match")
    o = osm.assign(source="OpenStreetMap", in_both=osm.site_id.isin(p.osm_match.dropna()))
    fill = o.division.eq("unknown") & o.site_id.isin(got.index)
    o.loc[fill, "tag"] = "overture=" + o.site_id[fill].map(got.category).astype(str)
    o.loc[fill, "division"] = o.site_id[fill].map(got.division)
    new = p[p.osm_match.isna()]
    new = new.assign(site_id="OVT-" + new.overture_id.astype(str), source="Overture Maps",
                     in_both=False, tag="overture=" + new.category.astype(str))
    return pd.concat([o, new], ignore_index=True)[[*osm.columns, "source", "in_both",
                                                   "confidence"]]


def by_confidence(p: pd.DataFrame) -> pd.DataFrame:
    """Share of places also on OpenStreetMap, by confidence. Sets the cut-off with evidence."""
    band = pd.cut(p.confidence.astype(float), [0, .3, .5, .6, .7, .8, .9, 1.0], include_lowest=True)
    return p.osm_match.notna().groupby(band, observed=True).agg(places="size", on_osm="mean")


def unmatched(p: pd.DataFrame, n: int = 40) -> pd.Series:
    """Most common categories that only the last resort, or nothing, could place."""
    return p[p.rule.isin(["top", "nothing"])].path.value_counts().head(n)


def release(path: Path) -> str | None:
    """Release date if the file name carries one."""
    m = re.search(r"20\d\d-\d\d-\d\d", path.name)
    return m.group() if m else None
