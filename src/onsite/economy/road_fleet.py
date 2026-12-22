"""Road vehicles: counts from the vehicle census, growth from Recon."""
from __future__ import annotations

import pandas as pd

TYPES = {"cars": (["passenger"], 241), "light_commercials": (["lcv"], 242),
         "rigid_trucks": (["light_rigid", "heavy_rigid"], 289),
         "articulated_trucks": (["articulated"], 290), "buses": (["light_bus", "heavy_bus"], 291)}
HEAVY = {"articulated", "heavy_rigid", "heavy_bus"}


def census_by_sa2(census: pd.DataFrame, weights: pd.DataFrame) -> pd.DataFrame:
    """Vehicles by SA2, using SERVO's postcode shares: heavy vehicles by where they are likely
    garaged, others by number of mesh blocks."""
    parts = []
    for name, (classes, _) in TYPES.items():
        for c in classes:
            w = weights[weights.scheme.eq("hv_garaging" if c in HEAVY else "mb_count")]
            v = census[census.servo_class.eq(c)].merge(w, left_on="postcode", right_on="poa")
            parts.append(pd.DataFrame({"sa2_code": v.sa2_code.astype(str), "type": name,
                                       "vehicles": v.no_vehicles * v.weight}))
    return pd.concat(parts).groupby(["sa2_code", "type"]).vehicles.sum().unstack(fill_value=0)


def project(base: pd.DataFrame, recon: pd.DataFrame, base_year: int) -> pd.DataFrame:
    """Census counts grown by Recon's change since the base year in each SA2.

    Where Recon has no vehicles of a type in an SA2, its state's growth is used.
    """
    r = recon.assign(sa2_code=recon.SA2_CODE21.astype(str))
    out = []
    for name, (_, item) in TYPES.items():
        p = r[r.item.eq(item)].pivot(index="sa2_code", columns="year", values="value")
        state = p.groupby(p.index.str[0]).sum()
        state = state.div(state[base_year], axis=0)
        own = p[p[base_year] > 0].div(p[base_year], axis=0)
        b = base[name]
        g = own.reindex(b.index)
        fill = state.reindex(b.index.str[0]).set_index(b.index)
        g = g.fillna(fill).fillna(1.0)
        out.append(g.mul(b, axis=0).reset_index().melt("sa2_code", var_name="year",
                                                       value_name="vehicles").assign(type=name))
    d = pd.concat(out, ignore_index=True)
    return d[d.year.ge(base_year)]


def output_index(output: pd.DataFrame, base_year: int) -> pd.DataFrame:
    """Recon real output by state and two-digit industry, base year = 1. Iron ore stands alone."""
    o = output[output.measure.eq("Output by IOIG")].copy()
    code = o.category.str[:4]
    o["industry"] = code.str[:2].where(code.ne("0801"), "0801")
    t = o.groupby(["region", "industry", "year"]).value.sum().unstack()
    return t[t[base_year] > 0].div(t[base_year], axis=0).stack().rename("index").reset_index()
