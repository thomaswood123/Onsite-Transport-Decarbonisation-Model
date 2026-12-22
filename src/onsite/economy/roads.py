"""Quickest-route distances on the OpenStreetMap road network (tertiary roads and above)."""
from __future__ import annotations

from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.spatial import cKDTree

ONE_WAY, REVERSED = 20, 40  # offsets on the road class code
EARTH_KM = 6371.0


def xy(lat, lon) -> np.ndarray:
    """Position in km on a sphere, in three dimensions. Straight-line distance between two
    results is right to within a metre or so for places up to 20 km apart."""
    lat, lon = np.radians(np.asarray(lat, float)), np.radians(np.asarray(lon, float))
    return EARTH_KM * np.c_[np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)]


class Roads:
    def __init__(self, s, e, metres, code, lat, lon, speeds_kmh: list[float]):
        s, e, code = np.asarray(s), np.asarray(e), np.asarray(code)
        km = np.maximum(np.asarray(metres, float), 0.1) / 1000
        base = code % 20
        hours = km / np.asarray(speeds_kmh, float)[base]
        fwd, back = code < REVERSED, (code < ONE_WAY) | (code >= REVERSED)
        i, j = np.r_[s[fwd], e[back]], np.r_[e[fwd], s[back]]
        h, k = np.r_[hours[fwd], hours[back]], np.r_[km[fwd], km[back]]
        # Two roads can join the same pair of nodes. Keep the quicker one.
        order = np.lexsort((h, j, i))
        i, j, h, k = i[order], j[order], h[order], k[order]
        first = np.r_[True, (i[1:] != i[:-1]) | (j[1:] != j[:-1])]
        self.n = len(lat)
        shape = (self.n, self.n)
        self.time = coo_matrix((h[first], (i[first], j[first])), shape).tocsr()
        self.length = coo_matrix((k[first], (i[first], j[first])), shape).tocsr()
        # Snap only to nodes on roads a delivery can turn off, in the networks that matter.
        _, part = connected_components(self.time, directed=True, connection="strong")
        size = np.bincount(part)
        usable = np.zeros(self.n, bool)
        local = base >= 4
        usable[s[local]] = usable[e[local]] = True
        self.nodes = np.flatnonzero(usable & (size[part] > 0.01 * self.n))
        self.tree = cKDTree(xy(np.asarray(lat)[self.nodes], np.asarray(lon)[self.nodes]))

    @classmethod
    def load(cls, path: str | Path, speeds_kmh: list[float]) -> Roads:
        r = np.load(path)
        return cls(r["s"], r["e"], r["m"], r["c"], r["lat"], r["lon"], speeds_kmh)

    def snap(self, lat, lon, max_km: float) -> np.ndarray:
        """Nearest road node, or -1 where the nearest road is too far (an island, usually)."""
        d, i = self.tree.query(xy(lat, lon))
        return np.where(d <= max_km, self.nodes[i], -1)

    def _one_way(self, origin: int, targets: np.ndarray, reverse: bool):
        g, length = (self.time.T.tocsr(), self.length.T.tocsr()) if reverse \
            else (self.time, self.length)
        hours, prev = dijkstra(g, indices=origin, return_predecessors=True)
        # Add up road length along each quickest route by repeatedly doubling the step.
        has = np.flatnonzero(prev >= 0)
        jump = np.arange(self.n)
        jump[has] = prev[has]
        km = np.zeros(self.n)
        km[has] = np.asarray(length[prev[has], has]).ravel()
        while (jump != origin)[has].any():
            km = km + km[jump]
            jump = jump[jump]
        return hours[targets], np.where(np.isfinite(hours[targets]), km[targets], np.nan)

    def round_trip(self, origin: int, targets: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Hours and km from the origin to each target and back, driving time only."""
        out_h, out_km = self._one_way(origin, targets, False)
        back_h, back_km = self._one_way(origin, targets, True)
        return out_h + back_h, out_km + back_km
