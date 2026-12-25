"""Price of renewable diesel by year.

Australia can draw on a fixed amount of fuel made from fats and oils (HEFA), imports included. Past that, the next
litre is made here from sugar and grain (alcohol to jet, AtJ) or from straw, bagasse and rubbish (Fischer-Tropsch,
FT). One market serves everyone, so every buyer pays what the dearest litre in use costs. The price rises as aircraft,
ships and the sites in this model use up the HEFA."""
from __future__ import annotations

import numpy as np
import pandas as pd

SOURCES = ("hefa", "atj", "ft")
YEARS = range(2026, 2051)


def between(table: dict, year) -> float:
    at = sorted(table)
    return float(np.interp(year, at, [table[k] for k in at]))


def cost(row: dict, case: str) -> float:
    """A$ a litre to make in 2025. The study gives two views of the future; the middle is their average."""
    return {"low": row["low"], "high": row["high"]}.get(case, (row["low"] + row["high"]) / 2)


def growth(v: dict, year: int) -> float:
    """How much more domestic advanced fuel there could be than in 2030, as new crops and collection build up."""
    s, limit = v["fuel_supply"], v["clean_fuel_supply"]["all"]
    base = sum(r["gl"] for r in v["fuel_costs"]["advanced"])
    end = (limit - s["hefa_domestic"]) / base
    return between({s["advanced_from"]: 1.0, 2050: end}, year)


def stack(v: dict, year: int, case: str = "central") -> list[dict]:
    """Fuel that could be had in a year, cheapest first: litres (billion), price at site and source. HEFA rises from
    fats to oilseeds as it is used up. What is added to the cost of making it (excise, delivery, margin) is whatever
    brings fuel from fats to the price set in the register, and is the same for every source and case."""
    c, s = v["fuel_costs"], v["fuel_supply"]

    def fats(which):
        return np.mean([cost(c["hefa"][k], which) for k in ("tallow", "cooking_oil")])
    add = v["renewable_diesel"]["price"] - fats("central")
    out = [{"source": "hefa", "name": "hefa", "gl": s["hefa"], "from": fats(case) + add,
            "to": cost(c["hefa"]["canola"], case) + add}]
    if year < s["advanced_from"]:
        return out
    size = growth(v, year)
    more = [{"source": r["source"], "name": r["name"], "gl": r["gl"] * size,
             "from": cost(r, case) * (1 - c["fall"][r["source"]]) ** (year - 2025) + add}
            for r in c["advanced"]]
    return out + sorted((r | {"to": r["from"]} for r in more), key=lambda r: r["from"])


def price(v: dict, year: int, demand: float, case: str = "central") -> dict:
    """Price of the last litre needed, and where the litres come from. Straight lines join the middle of each source, so
    that the price does not jump when one runs out. If there is not enough, the dearest source sets the price."""
    q = stack(v, year, case)
    at, p, top = [0.0, q[0]["gl"]], [q[0]["from"], q[0]["to"]], q[0]["gl"]
    for r in q[1:]:
        at.append(top + r["gl"] / 2)
        p.append(max(r["from"], p[-1]))
        top += r["gl"]
    got, left = dict.fromkeys(SOURCES, 0.0), demand
    for r in q:
        take = min(left, r["gl"])
        got[r["source"]] += take
        left -= take
    return {"price": float(np.interp(demand, at, p)), **got, "short": left, "supply": top}


def outside(v: dict, year: int, case: str = "central") -> float:
    """Aircraft, ships and other users outside this model, billion litres a year."""
    return between(v["fuel_demand"]["outside"]["high" if case == "high" else "central"], year)


def path(v: dict, case: str | None = None) -> pd.DataFrame:
    """Price and sources in each year, on the way to net zero in 2050. v: the register's values by name."""
    case = case or v["renewable_diesel"].get("case", "central")
    rows = []
    for y in YEARS:
        ours, other = between(v["fuel_demand"]["sites"], y), outside(v, y, case)
        one = price(v, y, ours + other, case)
        if case == "flat":
            one["price"] = v["renewable_diesel"]["price"]
        rows.append({"year": y, "sites_gl": ours, "outside_gl": other, **one})
    return pd.DataFrame(rows)


def prices(v: dict, case: str | None = None) -> dict:
    """A$ a litre at site by year. It stays level after 2050."""
    p = path(v, case)
    return dict(zip(p.year.astype(int), p.price))


def from_register(reg: dict, years: np.ndarray) -> np.ndarray:
    """The same, for a register held as entries with a value, as an array over the years asked for."""
    p = prices({k: q["value"] for k, q in reg.items()})
    return np.interp(years, list(p), list(p.values()))
