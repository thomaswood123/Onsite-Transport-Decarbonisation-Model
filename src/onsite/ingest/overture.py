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
    """Adds the ANZSIC division and what decided it: category, words, top, name or nothing."""
    known = {c: d for d, cs in rules["categories"].items() for c in cs}
    words = [(d, set(ws)) for d, ws in rules["words"]]
    vague = set(rules["vague"])

    def one(path: str) -> tuple[str, str]:
        steps = [s for s in path.split(">") if s][::-1]
        for s in steps:
            if s in known:
                return known[s], "category"
        for s in steps:
            for d, ws in words:
                if ws & set(s.split("_")):
                    return d, "words"
        if steps and steps[-1] in rules["top"]:
            return rules["top"][steps[-1]], "top"
        return "unknown", "nothing"

    table = {k: one(k) for k in p.path.unique()}
    out = p.assign(division=[table[k][0] for k in p.path], rule=[table[k][1] for k in p.path])
    ask = out.division.eq("unknown") | p.path.str.split(">").str[-1].isin(vague)
    named = by_name(out.name[ask], rules["names"]).dropna()
    out.loc[named.index, "division"] = named
    out.loc[named.index, "rule"] = "name"
    return out


def by_name(name: pd.Series, patterns: list) -> pd.Series:
    """Division suggested by a word in the business name, or missing."""
    name = name.fillna("").str.lower()
    out = pd.Series(None, index=name.index, dtype="object")
    for d, pattern in patterns:
        left = out.isna()
        hit = name[left].str.contains(rf"\b(?:{pattern})(?!\w)", regex=True)
        out.loc[hit[hit].index] = d
    return out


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
    """Keeps the most certain of several Overture entries for one business: the same name within
    km, or one industry with most words shared within half that distance."""
    p = p.sort_values("confidence", ascending=False, kind="stable").reset_index(drop=True)
    at = xy(p.latitude, p.longitude)
    pairs = cKDTree(at).query_pairs(km, output_type="ndarray")
    pairs.sort(axis=1)
    a, b = pairs[:, 0], pairs[:, 1]
    k = pd.factorize(pd.Series(_key(p.name)))[0]
    blank = _key(p.name) == ""
    same = (k[a] == k[b]) & ~blank[a]
    d = pd.factorize(p.division)[0]
    close = ~same & (d[a] == d[b]) & (np.linalg.norm(at[a] - at[b], axis=1) <= km / 2)
    words = p.name.map(tokens).to_numpy()
    alike = [j for i, j in zip(a[close], b[close])
             if len(words[i] & words[j]) >= max(1, 0.6 * min(len(words[i]), len(words[j])))]
    return p.drop(index=np.union1d(b[same], alike).astype(int)).reset_index(drop=True)


def likely_home(p: pd.DataFrame, osm: pd.DataFrame, rules: dict, km: float) -> pd.Series:
    """Trades, drivers, consultants, home salons and similar with no shop, cafe, factory or the
    like close by. The address is probably someone's home, so the business is counted by area
    and not listed. Only mapped or well-supported neighbours count."""
    check = rules["home_check"]
    small = p.brand.isna() & (p.division.isin(check["divisions"])
                              | p.path.str.split(">").str[0].isin(check["categories"]))
    firm = p[~small & (p.confidence.astype(float) >= rules["well_supported"])]
    near = pd.concat([x.loc[~x.division.isin([*check["divisions"], "unknown"]),
                            ["latitude", "longitude"]] for x in (firm, osm)])
    if near.empty:
        return small
    gap = cKDTree(xy(near.latitude, near.longitude)).query(xy(p.latitude, p.longitude))[0]
    return small & (gap > km)


def combine(osm: pd.DataFrame, p: pd.DataFrame) -> pd.DataFrame:
    """OpenStreetMap premises plus the Overture ones it lacks. Where a matched OpenStreetMap place
    has no clear industry, Overture's is used."""
    got = p[p.osm_match.notna() & p.division.ne("unknown")].drop_duplicates("osm_match") \
        .set_index("osm_match")
    o = osm.assign(source="OpenStreetMap", dataset=None, in_both=osm.site_id.isin(p.osm_match.dropna()))
    fill = o.division.eq("unknown") & o.site_id.isin(got.index)
    o.loc[fill, "tag"] = "overture=" + o.site_id[fill].map(got.category).astype(str)
    o.loc[fill, "division"] = o.site_id[fill].map(got.division)
    new = p[p.osm_match.isna()]
    new = new.assign(site_id="OVT-" + new.overture_id.astype(str), dataset=new.source,
                     source="Overture Maps",
                     in_both=False, tag="overture=" + new.category.astype(str))
    return pd.concat([o, new], ignore_index=True)[[*osm.columns, "source", "dataset",
                                                   "in_both", "confidence"]]


def balance(p: pd.DataFrame, limit: pd.DataFrame, rules: dict) -> pd.Series:
    """Which premises to keep. Overture lists many closed businesses, so it cannot set the count.

    - Anything on OpenStreetMap stays.
    - Branches of a brand, and divisions ABS does not count fully, stay if well supported.
    - Other businesses fill the ABS count of businesses with premises, most certain first: within
      each SA3, then, for well-supported places only, from what is left in the state.
    limit holds sa2_code, division and the number of businesses with premises.
    """
    sure = p.confidence.astype(float).fillna(0)
    sure = sure.mask(p.dataset.isin(rules["official_lists"]), 1.0)
    strong = sure >= rules["well_supported"]
    osm = p.source.eq("OpenStreetMap")
    free = p.brand.notna() | ~p.division.isin(rules["held_to_abs"])
    keep = osm | (free & strong)
    lone = p.brand.isna() & p.division.isin(rules["held_to_abs"])
    for digits, pool in ((3, lone & ~osm), (1, lone & ~osm & strong)):
        n = 5 if digits == 3 else 1
        room = limit.with_premises.groupby([limit.sa2_code.str[:n], limit.division]).sum()
        area = [p.sa2_code.str[:n], p.division]
        used = (keep & lone).groupby(area).transform("sum")
        most = pd.Series(room.reindex(pd.MultiIndex.from_arrays(area)).fillna(0).to_numpy(),
                         index=p.index)
        ask = pool & ~keep
        place = sure[ask].groupby([a[ask] for a in area]).rank(method="first", ascending=False)
        keep |= (place <= (most - used)[ask]).reindex(p.index, fill_value=False)
    return keep


def by_confidence(p: pd.DataFrame) -> pd.DataFrame:
    """Share of places also on OpenStreetMap, by confidence. Sets the cut-off with evidence."""
    band = pd.cut(p.confidence.astype(float), [0, .3, .5, .6, .7, .8, .9, 1.0], include_lowest=True)
    return p.osm_match.notna().groupby(band, observed=True).agg(places="size", on_osm="mean")


def unmatched(p: pd.DataFrame, n: int = 40) -> pd.Series:
    """Most common categories left with no clear industry."""
    return p[p.division.eq("unknown")].path.value_counts().head(n)


def release(path: Path) -> str | None:
    """Release date if the file name carries one."""
    m = re.search(r"20\d\d-\d\d-\d\d", path.name)
    return m.group() if m else None
