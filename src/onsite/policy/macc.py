"""Abatement cost of each option at each site, and the cost curve they make.

For one site, one kind of work and one start year, every option is set against carrying on with diesel:

    cost per tonne = present value of extra cost / present value of tonnes avoided

over the shorter of the equipment's life and the years the site has left. Tonnes are what the site's engines no
longer emit, less what is emitted to make the power that replaces the diesel.

Two views. "economy" uses the government's discount rate and leaves out taxes and credits. "owner" uses the return
the owner needs and the fuel price after tax credits. Neither counts a carbon price, because the result is what a
carbon price would be compared with.

Options for the same work replace each other, so they cannot simply be ranked and added up. For each kind of work
the curve keeps the cheapest way to reach each depth of cut, and prices the step from one to the next. Renewable
diesel can take over any litre that is left, so no step dearer than renewable diesel is kept."""
from __future__ import annotations

import numpy as np
import pandas as pd

from onsite.policy import fuel

PARTS = ["machines", "chargers", "site_works", "early", "lost_output", "upkeep", "diesel", "power"]
VIEWS = ("economy", "owner")
NAMES = {"battery": "Battery machines", "hybrid": "Hybrid machines", "grid": "Grid, solar and batteries",
         "convert": "Convert the whole mine", "renewable_diesel": "Renewable diesel",
         "trolley": "Overhead lines on the ramps", "trolley_clean": "Overhead lines on new wind and solar",
         "battery_clean": "Battery machines on new wind and solar",
         "convert_clean": "Convert the whole mine on new wind and solar",
         "grid_clean": "Solar, wind and batteries on site"}


def factor(rate: float, years: float) -> float:
    """Present value of 1 a year for this many years, paid at the end of each."""
    return years if rate == 0 else (1 - (1 + rate) ** -years) / rate


def between(table: dict, year) -> np.ndarray:
    """Value in a year from a table of years, straight lines between and flat outside."""
    at = sorted(table)
    return np.interp(year, at, [table[k] for k in at])


def mean_ahead(table: dict, start: int, years: float, rate: float) -> float:
    """Discounted average of a yearly table over a machine's working life."""
    t = np.arange(max(1, round(years)))
    w = (1 + rate) ** -(t + 1.0)
    return float((between(table, start + t) * w).sum() / w.sum())


def suited(pair: list, year: int, first: int = 2026, full: int = 2045) -> float:
    return float(pair[0] + (pair[1] - pair[0]) * np.clip((year - first) / (full - first), 0, 1))


def cheaper(start: float, fall: float, year: int, first: int = 2026) -> float:
    return start * (1 - fall) ** max(0, year - first)


class Inputs:
    """The register's central values in one place, or low and high for a test."""

    def __init__(self, reg: dict, policy: dict):
        self.v = {k: reg[k]["value"] for k in reg}
        self.credit = policy["credit"]
        self.tonnes = 2.71
        self.fuel = fuel.prices(self.v)                              # renewable diesel, A$ a litre by year

    def rate(self, view: str, buyer: str) -> float:
        return self.v["social_rate"] if view == "economy" else self.v["hurdle_rate"][buyer]["central"]

    def wear(self, move: str) -> float:
        """Replacement batteries, A$ for each kWh used."""
        return self.v["haul_battery_wear"]["central"] if move in self.v["transition_extras"]["wear_moves"] else 0.0

    def spare(self, move: str) -> float:
        """Battery machines needed for each diesel one."""
        return 1 + self.v["vehicle_costs"][move].get("spare", self.v["transition_extras"]["spare_battery_vehicles"])

    def diesel(self, view: str, on_road: bool) -> float:
        """A$ a litre. The economy view takes out excise. An owner off road gets all of it back, so both agree."""
        p, x = self.v["diesel_price"]["central"], self.v["transition_extras"]["excise"]
        return p - x if view == "economy" or not on_road else p - self.credit["on_road"]


def machine_option(x: Inputs, view: str, move: str, option: str, n: float, ml: float, year: int, left: float,
                   power: dict) -> dict | None:
    """Swap n machines that burn ml million litres a year. power: price in A$ per MWh and tonnes per MWh by year."""
    v = x.v["vehicle_costs"][move]
    h = x.v["plug_in_hybrid"]["moves"].get(move)
    if option == "hybrid" and (h is None or year < h["on_sale"]) or option == "battery" and year < v["on_sale"]:
        return None
    r, life = x.rate(view, v["buyer"]), min(min(v["turnover"], 20), left)
    if life < 3 or n <= 0 or ml <= 0:
        return None
    pv, price, lost = factor(r, life), v["price"], x.v["lost_output"]["moves"][move]
    d = x.diesel(view, v["credit"] == "on_road")
    if option == "battery":
        does = suited(v["suits"], year)
        gap = v.get("extra_named", v["extra"])[1]
        extra = x.spare(move) * price * (1 + cheaper(gap, v["fall"], year)) - price
        saved, kwh = 1.0, v["kwh"]
        chargers = v["charger"] * pv / factor(r, 15)
        upkeep = price * v["upkeep"] * v["saving"] * pv
        if move in ("ug_haul", "ug_crew"):
            upkeep += x.v["transition_extras"]["ventilation_per_litre"] * ml * 1000 / n * pv
    else:
        does = h["suits"]
        extra = price * cheaper(h["extra"], x.v["plug_in_hybrid"]["extra_fall"], year)
        saved, kwh = h["cut"], h["plug"] * v["kwh"]
        chargers = v["charger"] * x.v["plug_in_hybrid"]["charger"] * pv / factor(r, 15) if h["plug"] else 0.0
        upkeep = 0.0
    works = early = 0.0
    small = x.v["site_conversion"]["small"].get(move) if option == "battery" else None
    if small:
        works, early = small["works"], small["written_off"] * price
    m = n * does / 1000                                            # machines, with money in A$ thousand
    litres = ml * does * saved
    gwh = ml * does * kwh
    return tidy({"machines": -m * extra, "chargers": -m * chargers, "site_works": -m * works, "early": -m * early,
                 "lost_output": -m * lost["value"] * lost[option], "upkeep": m * upkeep, "diesel": litres * d * pv,
                 "power": -gwh * (power["price"] / 1000 + x.wear(move)) * pv},
                litres, gwh, m * 1000, year, life, r, x, power)


def whole_mine(x: Inputs, view: str, mineral: str, trucks: float, haul: float, support: float, support_n: float,
               site_ml: float, year: int, left: float, power: dict, scale: float = 1.0) -> dict | None:
    """Convert a large open cut: haul trucks, chargers, site works, support machines and lost output. haul and
    support are in million litres a year. scale: truck price against the 240 tonne class."""
    c, buyer = x.v["site_conversion"], "major"
    if year < x.v["battery_truck_available"]["central"] or trucks <= 0:
        return None
    r, life = x.rate(view, buyer), min(x.v["haul_truck_life"], left)
    if life < 4:
        return None
    pv = factor(r, life)
    diesel, batt = x.v["haul_truck_price_diesel"]["central"] * scale, x.v["haul_truck_price_battery"]["central"] * scale
    batt = cheaper(batt, x.v["haul_truck_price_battery_fall"]["central"], year)
    more = 1 + x.v["haul_extra_trucks"]["central"]
    ma, d = x.v["haul_maintenance"], x.diesel(view, False)
    keep = haul * 1e6 / ma["litres_per_hour"] * ma["diesel_per_hour"] / 1e6
    kwh, wear = x.v["haul_kwh_per_litre"]["central"], x.v["haul_battery_wear"]["central"]
    gwh = haul * kwh
    # A fleet changed as one is on average half way through its life.
    early = trucks * diesel * 0.5 * (1 - c["resale"])
    s = x.v["vehicle_costs"]["mine_support"]
    does = suited(s["suits"], year)
    # Support machines change as they fall due, so on average half way through the ramp.
    late = (1 + r) ** -(c["support_life"] / 2 if life > c["support_life"] / 2 else 0)
    ps = factor(r, max(1.0, life - c["support_life"] / 2)) * late
    ns, sl = support_n * does / 1000, support * does
    gap = s["price"] * (x.spare("mine_support") * (1 + cheaper(s["extra"][1], s["fall"], year)) - 1)
    part = min(1.0, factor(r, max(1.0, life - c["support_life"] / 2)) / factor(r, s["turnover"]))
    day = x.v["lost_output"]["haul_value"][mineral] / 1000
    out = {"machines": -trucks * (more * batt - diesel) - ns * gap * late * part,
           "chargers": -trucks * more * scale * x.v["haul_charging"]["central"] * pv
                       / factor(r, c["charger_life"]) - ns * s["charger"] * late * part,
           "site_works": -(c["works_fixed"] + c["works_per_ml"] * site_ml), "early": -early,
           "lost_output": -trucks * day * x.v["lost_output"]["site_days"]["battery"],
           "upkeep": keep * x.v["haul_maintenance"]["saving"]["central"] * pv + ns * s["price"] * s["upkeep"] * s["saving"] * ps,
           "diesel": haul * d * pv + sl * d * ps,
           "power": -(gwh * (power["price"] / 1000 + wear) * pv + sl * s["kwh"] * (power["price"] / 1000 + x.wear("mine_support")) * ps)}
    litres = haul + sl * ps / pv                                    # yearly equal of support machines' slower change
    return tidy(out, litres, gwh + sl * s["kwh"] * ps / pv, trucks * more + ns * 1000, year, life, r, x, power)


def mine_hybrids(x: Inputs, view: str, trucks: float, haul: float, year: int, left: float, power: dict,
                 scale: float = 1.0) -> dict | None:
    """Hybrid kits or trucks as haul trucks fall due. No site conversion."""
    h = x.v["plug_in_hybrid"]
    k = h["large_haul"]
    r, life = x.rate(view, "major"), min(x.v["haul_truck_life"], left)
    if year < k["on_sale"] or life < 3:
        return None
    pv = factor(r, life)
    gwh = haul * k["plug"] * x.v["haul_kwh_per_litre"]["central"]
    out = {"machines": -trucks * cheaper(k["kit"]["central"], h["extra_fall"], year) * scale,
           "chargers": -trucks * scale * x.v["haul_charging"]["central"] * h["charger"] * pv / factor(r, 20),
           "diesel": haul * k["cut"] * x.diesel(view, False) * pv, "power": -gwh * power["price"] / 1000 * pv}
    return tidy(out, haul * k["cut"], gwh, trucks, year, life, r, x, power)


def trolley_lines(x: Inputs, view: str, haul: float, year: int, left: float, power: dict) -> dict | None:
    """Overhead lines on the main ramps, with the trucks fitted to use them."""
    t, life = x.v["trolley"], min(x.v["haul_truck_life"], left)
    r = x.rate(view, "major")
    if life < 5:
        return None
    pv, ml = factor(r, life), haul * t["fuel_replaced"]["central"]
    gwh = ml * t["kwh_per_litre"]
    out = {"site_works": -ml / t["ml_per_km"] * t["per_km"], "diesel": ml * x.diesel(view, False) * pv,
           "power": -gwh * power["price"] / 1000 * pv}
    return tidy(out, ml, gwh, 0.0, year, life, r, x, power)


def fixed_option(x: Inputs, view: str, ml: float, year: int, left: float, power: dict) -> dict | None:
    """Generators and pumps moved to grid power, or to solar, wind and batteries on site."""
    f, life = x.v["fixed_plant"], min(x.v["fixed_plant"]["life"], left)
    r = x.rate(view, "major")
    if life < 3 or ml <= 0:
        return None
    pv, ml = factor(r, life), ml * f["share"]                       # backup and portable sets stay on fuel
    gwh = ml * f["kwh_per_litre"]
    out = {"site_works": -ml * f["capital"], "diesel": ml * x.diesel(view, False) * pv,
           "power": -gwh * power["price"] / 1000 * pv}
    return tidy(out, ml, gwh, 0.0, year, life, r, x, power)


def clean_fuel(x: Inputs, view: str, ml: float, year: int, left: float) -> dict:
    """Renewable diesel for litres that are left. Its cost does not depend on the machine. It is bought every year, so
    a site that starts now also pays the higher prices ahead, as a battery truck bought now runs for years."""
    r, life = x.rate(view, "major"), max(1.0, min(15.0, left))
    pv = factor(r, life)
    out = {"diesel": -ml * (mean_ahead(x.fuel, year, life, r) - x.v["diesel_price"]["central"]) * pv}
    return tidy(out, ml, 0.0, 0.0, year, life, r, x, {"ef": {2026: 0.0}, "price": 0.0},
                keep=x.v["removals"]["never_zero"])


def tidy(parts, litres, gwh, n, year, life, r, x, power, keep=0.0) -> dict:
    pv = factor(r, life)
    tail = litres * x.tonnes * (1 - keep)                            # thousand tonnes a year
    made = gwh * mean_ahead(power["ef"], year, life, r)              # GWh x t per MWh = thousand tonnes
    gain = sum(parts.values())
    full = {k: parts.get(k, 0.0) for k in PARTS}
    capital = -(full["machines"] + full["chargers"] + full["site_works"])
    return full | {"gain": gain, "ml": litres, "gwh": gwh, "n": n, "tail_kt": tail, "net_kt": tail - made,
                   "years": life, "capital_m": capital, "cost_yearly_m": -gain / pv,
                   "per_t": -gain / pv / (tail - made) * 1000 if tail - made > 1e-6 else np.nan,
                   "per_t_tail": -gain / pv / tail * 1000}


def envelope(points: list[dict], ceiling: float) -> list[dict]:
    """The cheapest way to reach each depth of cut. points: options that replace each other, with net_kt and
    cost_yearly_m. ceiling: cost per tonne above which renewable diesel is used instead. Returns the steps kept,
    each with the added tonnes and the cost of the step alone.

    If any option saves money, the first step is the one that saves the most dollars. Ranking savings by dollars per
    tonne would put first whatever cuts the fewest tonnes (Taylor, Energy Policy, 2012)."""
    left = [p for p in points if p["net_kt"] > 1e-6]
    out, at_t, at_c = [], 0.0, 0.0

    def keep(p):
        out.append(p | {"step_kt": p["net_kt"] - at_t, "step_cost_m": p["cost_yearly_m"] - at_c,
                        "step_per_t": (p["cost_yearly_m"] - at_c) / (p["net_kt"] - at_t) * 1000})
    best = min(left, key=lambda p: (p["cost_yearly_m"], -p["net_kt"]), default=None)
    if best and best["cost_yearly_m"] < 0:
        keep(best)
        at_t, at_c = best["net_kt"], best["cost_yearly_m"]
    while True:
        go = [p for p in left if p["net_kt"] > at_t + 1e-9]
        if not go:
            return out
        ahead = [(p["cost_yearly_m"] - at_c) / (p["net_kt"] - at_t) * 1000 for p in go]
        i = int(np.argmin(ahead))
        if ahead[i] > ceiling:
            return out
        keep(go[i])
        at_t, at_c = go[i]["net_kt"], go[i]["cost_yearly_m"]


def carbon_path(p: dict, supply: str, share_now: float | None = None, share_later: float | None = None,
                later: int = 2030) -> dict:
    """Tonnes per MWh by year. Grids have a published path. A site with its own station has its fossil
    rate times the share not met by its wind and solar."""
    if supply in p["grid"]:
        return {int(k): float(v) for k, v in p["grid"][supply].items()}
    base = p["station"][supply]
    now = 0.0 if share_now is None or np.isnan(share_now) else share_now
    then = now if share_later is None or np.isnan(share_later) else share_later
    return {2026: base * (1 - now), later: base * (1 - then)}


def site_supply(sites: pd.DataFrame, known: pd.DataFrame, x: Inputs, regions: dict) -> dict:
    """Power price and emission rate at each site. known: supplies confirmed by a source, by site_id. Others take the
    grid of their state, or a gas station where the mine is known to be off the grid."""
    p, price = x.v["power_emissions"], x.v["electricity_price"]
    k, out = known.set_index("site_id"), {}
    for r in sites.itertuples():
        if r.site_id in k.index:
            q = k.loc[r.site_id]
            out[r.site_id] = {"supply": q.supply, "price": price[q.price_region]["central"], "found": True,
                              "ef": carbon_path(p, q.supply, q.share_now, q.share_later,
                                                int(q.later) if q.later == q.later else 2030)}
            continue
        region = regions.get(r.site_id) or p["default_region"][r.state]
        supply = {"pilbara": "gas", "goldfields": "gas", "swis": "wa_south"}.get(region) or p["default_supply"][r.state]
        out[r.site_id] = {"supply": supply, "price": price[region]["central"], "found": False,
                          "ef": carbon_path(p, supply)}
    return out


def clean(x: Inputs, supply: dict) -> dict:
    """The same site on new wind, solar and batteries for the added load."""
    c = x.v["clean_power"]
    return supply | {"price": supply["price"] + c["added_price"]["own" if supply["supply"] in x.v["power_emissions"][
        "station"] else "grid"], "ef": {2026: c["left"] * supply["ef"][min(supply["ef"])]}}


def options(x: Inputs, view: str, w: dict, year: int, power: dict) -> list[dict]:
    """Every option for one kind of work at one site. w: move, ml, n, left, and for a large mine mineral, support_ml,
    support_n, site_ml and scale."""
    best = clean(x, power)
    if w["move"] == "fixed":
        got = [("grid", fixed_option(x, view, w["ml"], year, w["left"], power)),
               ("grid_clean", fixed_option(x, view, w["ml"], year, w["left"], best))]
    elif w["move"] == "large_mine":
        a = (w["n"], w["ml"])
        got = [("hybrid", mine_hybrids(x, view, *a, year, w["left"], power, w["scale"]))]
        if not w["no_trolley"]:
            got += [("trolley", trolley_lines(x, view, w["ml"], year, w["left"], power)),
                    ("trolley_clean", trolley_lines(x, view, w["ml"], year, w["left"], best))]
        got += [(k, whole_mine(x, view, w["mineral"], *a, w["support_ml"], w["support_n"], w["site_ml"], year,
                               w["left"], q, w["scale"])) for k, q in (("convert", power), ("convert_clean", best))]
    else:
        got = [("hybrid", machine_option(x, view, w["move"], "hybrid", w["n"], w["ml"], year, w["left"], power)),
               ("battery", machine_option(x, view, w["move"], "battery", w["n"], w["ml"], year, w["left"], power)),
               ("battery_clean", machine_option(x, view, w["move"], "battery", w["n"], w["ml"], year, w["left"], best))]
    return [q | {"option": k} for k, q in got if q is not None]


def curve(x: Inputs, view: str, w: dict, year: int, power: dict, least: float = 0.5) -> tuple[list[dict], list[dict]]:
    """Every option at one site for one kind of work, and the steps its cost curve keeps. The last step puts
    renewable diesel in the litres that are left. least: share of the engine cut that must survive the emissions of
    the power used. Below it an option mostly moves the fuel from an engine to a power station, and its cost per
    tonne means little because it is divided by almost nothing."""
    every = options(x, view, w, year, power)
    fuel = w["ml"] + w.get("support_ml", 0.0)
    rd = clean_fuel(x, view, fuel, year, w["left"]) | {"option": "renewable_diesel"}
    steps = envelope([o for o in every if o["net_kt"] >= least * o["tail_kt"]], rd["per_t"])
    left = fuel - (steps[-1]["ml"] if steps else 0.0)
    if left > 1e-9:
        last = clean_fuel(x, view, left, year, w["left"]) | {"option": "renewable_diesel"}
        steps.append(last | {"step_kt": last["net_kt"], "step_per_t": last["per_t"],
                             "step_cost_m": last["cost_yearly_m"]})
    return [*every, rd], steps


def table(work: pd.DataFrame, supply: dict, x: Inputs, years: list[int], views=VIEWS,
          least: float = 0.5) -> tuple[pd.DataFrame, pd.DataFrame]:
    """work: one row for each site and kind of work, with ml, n and last_year. A site that shuts within
    three years of the start gets renewable diesel only."""
    every, steps = [], []
    for r in work.to_dict("records"):
        for y in years:
            w = r | {"left": float(r["last_year"] - y + 1)}
            if w["left"] < 1:
                continue
            for view in views:
                a, b = curve(x, view, w, y, supply[r["site_id"]], least)
                key = {"site_id": r["site_id"], "move": r["move"], "year": y, "view": view}
                every += [key | q for q in a]
                steps += [key | {"step": i, "left": w["left"], **{k: q[k] for k in (
                    "option", "step_kt", "step_per_t", "step_cost_m", "net_kt", "ml", "n", "capital_m", "gwh")}}
                    for i, q in enumerate(b)]
    return pd.DataFrame(every), pd.DataFrame(steps)


def stacked(steps: pd.DataFrame) -> pd.DataFrame:
    """Steps in order of cost, with running tonnes. Each kind of work's own steps rise in cost, so this
    never takes a deeper step before the one it builds on."""
    s = steps.sort_values(["step_per_t", "site_id", "move", "step"], ignore_index=True)
    s["upto_kt"] = s.step_kt.cumsum()
    return s


def stacked_all(steps: pd.DataFrame) -> pd.DataFrame:
    return pd.concat([stacked(g) for _, g in steps.groupby(["view", "year"])], ignore_index=True)


def work(s: pd.DataFrame, m: pd.DataFrame, last: pd.Series,
         reg: dict, cfg: dict, usual: pd.Series) -> pd.DataFrame:
    """One row for each site and kind of work: litres, machines and last year. At a large mine, haul trucks and support
    machines go together, because the mine converts as a whole. s: from transition.site_groups. usual: thousand litres a
    year that a machine at the listed price burns, by kind of work. A price goes with a size of machine, so n is
    litres over that, not the count at the site: a site's few big loaders do not get the price of a small forklift."""
    big = set(m.site_id)
    ml = s.pivot_table(index="site_id", columns="move", values="ml", aggfunc="sum").fillna(0.0)
    out = []
    for r in m.itertuples():
        a = ml.loc[r.site_id]
        out.append({"site_id": r.site_id, "move": "large_mine", "ml": a.large_haul, "n": r.central,
                    "support_ml": a.mine_support, "support_n": a.mine_support * 1000 / usual["mine_support"],
                    "site_ml": r.diesel_ml, "mineral": r.mineral, "scale": r.truck_scale,
                    "no_trolley": r.facility in cfg["no_trolley"]})
    for r in s.itertuples():
        if r.move == "large_haul" or (r.move == "mine_support" and r.site_id in big):
            continue
        out.append({"site_id": r.site_id, "move": r.move, "ml": r.ml,
                    "n": 0.0 if r.move == "fixed" else r.ml * 1000 / usual[r.move]})
    out = pd.DataFrame(out).fillna({"support_ml": 0.0, "support_n": 0.0, "site_ml": 0.0, "scale": 1.0, "mineral": "",
                                     "no_trolley": True})
    out["last_year"] = out.site_id.map(last).fillna(cfg["open_until"]).clip(upper=cfg["open_until"])
    return out


def changed(reg: dict, t: dict) -> dict:
    """A copy of the register with one test's change made."""
    import copy
    reg = copy.deepcopy(reg)
    for k, v in t.get("set", {}).items():
        if isinstance(v, dict):
            reg[k]["value"] |= v
        else:
            reg[k]["value"] = v
    for side in ("low", "high"):
        if side in t:
            reg[t[side]]["value"]["central"] = reg[t[side]]["value"][side]
    if t.get("no_lost"):
        lost = reg["lost_output"]["value"]
        lost["site_days"] = {k: 0 for k in lost["site_days"]}
        for q in lost["moves"].values():
            q["value"] = 0
    if "power" in t:
        reg["electricity_price"]["value"] = {k: {q: v * t["power"] for q, v in r.items()}
                                             for k, r in reg["electricity_price"]["value"].items()}
    return reg


def summary(steps: pd.DataFrame, at: list[float]) -> dict:
    """Tonnes available at or below each cost, thousand tonnes a year, and the average cost of all but the fuel step."""
    done = steps[~steps.option.eq("renewable_diesel")]
    return {f"upto_{int(k)}": steps.step_kt[steps.step_per_t <= k].sum() for k in at} | {
        "machines_kt": done.step_kt.sum(),
        "machines_per_t": done.step_cost_m.sum() / max(done.step_kt.sum(), 1e-9) * 1000,
        "fuel_kt": steps.step_kt.sum() - done.step_kt.sum()}


def tests(work_: pd.DataFrame, sites: pd.DataFrame, known: pd.DataFrame, regions: dict, reg: dict, policy: dict,
          cfg: dict) -> pd.DataFrame:
    """The curve with each input changed alone, economy view, main year."""
    rows = []
    for k, t in {"central": {"name": "Central settings"}, **cfg["tests"]}.items():
        x = Inputs(changed(reg, t), policy)
        got = table(work_, site_supply(sites, known, x, regions), x, [cfg["main_year"]], ("economy",), cfg["least_net"])[1]
        rows.append({"test": k, "name": t["name"], **summary(got, cfg["at"])})
    return pd.DataFrame(rows)


def fuel_years(x: Inputs, years: list[int]) -> pd.DataFrame:
    """Renewable diesel by year: price, range, sources and who uses it, and the average over the 15 years ahead for
    each view, which is what a site that starts then is charged in the curve."""
    p = fuel.path(x.v).set_index("year").reindex(years)
    for case in ("low", "high"):
        p[case] = pd.Series(fuel.prices(x.v, case)).reindex(years)
    share = {k: dict(p[k] / (p.hefa + p.atj + p.ft)) for k in ("hefa", "atj")}
    for view in VIEWS:
        r = x.rate(view, "major")
        p[f"ahead_{view}"] = [mean_ahead(x.fuel, y, 15, r) for y in years]
        for k, by in share.items():
            p[f"{k}_{view}"] = [mean_ahead(by, y, 15, r) for y in years]      # share of all litres sold in those years
    return p.reset_index()


def outlook(x: Inputs, years: list[int]) -> pd.DataFrame:
    """The prices and grid emissions behind the change in the curves from year to year."""
    v, rows = x.v, []
    support, loco, kit = v["vehicle_costs"]["mine_support"], v["vehicle_costs"]["trains"], v["plug_in_hybrid"]["large_haul"]["kit"]
    grid = v["power_emissions"]["grid"]
    for y in years:
        rows.append({"year": y, "fuel": x.fuel[y], "battery_truck_m": cheaper(v["haul_truck_price_battery"]["central"], v["haul_truck_price_battery_fall"]["central"], y),
                     "diesel_truck_m": v["haul_truck_price_diesel"]["central"],
                     "kit_m": cheaper(kit["central"], v["plug_in_hybrid"]["extra_fall"], y),
                     "support_extra": cheaper(support["extra"][1], support["fall"], y), "loco_extra": cheaper(loco["extra"][1], loco["fall"], y),
                     **{f"grid_{k}": float(between(grid[k], y)) for k in ("nsw", "qld", "wa_south", "wa_north")},
                     "value": float(between({int(k): q for k, q in v["value_of_emissions"].items() if str(k).isdigit()}, y))})
    return pd.DataFrame(rows)


def way(option: str, move: str) -> str:
    """Name of a way of cutting, narrow enough that its cost over the years is not a change in the mix."""
    option = option.replace("_clean", "")
    if option in ("battery", "hybrid"):
        where = {"large_mine": "large_mine", "ug_haul": "underground", "ug_crew": "underground"}.get(move, move)
        return f"{option}_{where}"
    return option


def by_way(every: pd.DataFrame, who: pd.Series, least: float) -> pd.DataFrame:
    """Average cost of each way of cutting for each company and year. Where an option can run on two power supplies,
    the cheaper one that passes the test in curve() stands for it."""
    e = every[every.net_kt.ge(least * every.tail_kt) & every.net_kt.gt(1e-6)]
    e = e.assign(way=[way(o, m) for o, m in zip(e.option, e.move)], company=e.site_id.map(who))
    key = ["at_price", "view", "year", "site_id", "move", "way"]
    e = e.sort_values("cost_yearly_m").drop_duplicates(key)
    both = pd.concat([e, e.assign(company="All companies")])
    g = both.groupby(["company", "way", "view", "at_price", "year"])[["net_kt", "cost_yearly_m"]].sum().reset_index()
    g["per_t"] = g.cost_yearly_m / g.net_kt * 1000
    return g


ELECTRIC = ["battery", "convert", "battery_clean", "convert_clean"]


def fuel_parity(every: pd.DataFrame, diesel: float) -> pd.DataFrame:
    """Price of renewable diesel at which a site spends the same on it as on electrifying the same work, A$ a litre before
    the fuel tax credit. Generators and pumps are left out.

    every: from table(), at one diesel price. An option's yearly cost is set against diesel, so cost over litres plus the
    diesel price is the cost of electrifying for each litre replaced. The diesel price cancels out.

    price: new wind and solar for the added load, so that both choices cut about nine tenths or more. own_power: the
    site's own supply. with_hybrids: the site could also run hybrids and burn less renewable diesel."""
    key = ["view", "year", "site_id"]
    e = every[every.option.isin([*ELECTRIC, "hybrid"]) & every.move.ne("fixed") & every.ml.gt(1e-9)]
    wide = e.pivot(index=[*key, "move"], columns="option", values=["cost_yearly_m", "ml"])
    rows = pd.DataFrame(index=wide.index)
    for new, names in {"clean": ("battery_clean", "convert_clean"), "own": ("battery", "convert"), "hybrid": ("hybrid",)}.items():
        for part, col in (("cost_yearly_m", "cost"), ("ml", "ml")):
            got = pd.Series(np.nan, wide.index)
            for n in names:
                if (part, n) in wide:
                    got = got.fillna(wide[part, n])
            rows[f"{new}_{col}"] = got
    rows = rows[rows.clean_cost.notna()].reset_index()
    g = rows.groupby(key)
    out = g[["clean_cost", "clean_ml", "own_cost", "own_ml"]].sum()
    out["price"] = diesel + out.clean_cost / out.clean_ml
    out["own_power"] = diesel + out.own_cost / out.own_ml
    # With hybrids, each kind of work takes the cheaper of renewable diesel alone or hybrids with less of it.
    code = g.ngroup().to_numpy()
    hc, hm = rows.hybrid_cost.fillna(1e9).to_numpy(), rows.hybrid_ml.fillna(0).to_numpy()
    ml, want = rows.clean_ml.to_numpy(), out.clean_cost.to_numpy()
    hm = np.minimum(hm, ml)
    low, high = np.full(len(out), -5.0), np.full(len(out), 100.0)            # A$ a litre above diesel
    for _ in range(60):
        mid = (low + high) / 2
        fuel = np.bincount(code, np.minimum(mid[code] * ml, hc + mid[code] * (ml - hm)), len(out))
        low, high = np.where(fuel < want, mid, low), np.where(fuel < want, high, mid)
    out["with_hybrids"] = diesel + high
    return out.rename(columns={"clean_ml": "electric_ml"})[["price", "own_power", "with_hybrids", "electric_ml"]].reset_index()

