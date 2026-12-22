"""Runs each pilot under each policy, in a central case and two cases that lean for and against
battery trucks, and tests one input at a time."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from onsite.decision import engine
from onsite.energy.fingerprint import OFFROAD
from onsite.technology.costs import Truck

ENDS = {"low": "high", "high": "low"}
TOGETHER = ("electricity_price", "hurdle_rate")
# Inputs with a range: label, assumption, key inside its value (or None), and key of helps_battery.
RANGED = {
    "Diesel truck price": ("haul_truck_price_diesel", None),
    "Battery truck price": ("haul_truck_price_battery", None),
    "Fall in battery truck price": ("haul_truck_price_battery_fall", None),
    "Electricity per litre replaced": ("haul_kwh_per_litre", None),
    "Battery wear": ("haul_battery_wear", None),
    "Maintenance saving": ("haul_maintenance", "saving"),
    "Charging equipment": ("haul_charging", None),
    "Electricity price": ("electricity_price", "*"),
    "Extra trucks for charging time": ("haul_extra_trucks", None),
    "Diesel price": ("diesel_price", None),
    "Year battery trucks are on sale": ("battery_truck_available", None),
    "Growth in carbon price": ("carbon_price", "growth"),
    "Return buyers need": ("hurdle_rate", "*"),
    "Years to full rollout": ("choice", "rollout_years"),
    "Extra price of an electric road truck": ("road_truck_price", "premium"),
    "Fall in that extra price": ("road_truck_price", "premium_fall"),
    "Electricity per km": ("road_truck_running", "kwh_per_km"),
    "Road truck maintenance saving": ("road_truck_running", "maintenance_saving"),
    "Road truck charger": ("road_truck_running", "charger"),
    "Extra road trucks": ("road_truck_running", "extra_trucks"),
    "Output lost while switching": ("lost_output", "range"),
}


def used(name: str) -> bool:
    """Ranged inputs for other vehicle groups are drawn in transition.py, not here."""
    return any(a == name for a, _ in RANGED.values())


def pick(register: dict, lean: dict[str, str]) -> dict:
    """Values with every range settled. lean maps a RANGED label to "for" or "against" battery."""
    out = {}
    for name, item in register.items():
        value, helps = item["value"], item.get("helps_battery")

        def end(key, label, helps=helps):
            side = lean.get(label, lean.get("*", "central"))
            if side == "central":
                return "central"
            best = helps[key] if isinstance(helps, dict) else helps
            return best if side == "for" else ENDS[best]

        if helps is None or not used(name):
            out[name] = value
            continue
        label = {(a, k): n for n, (a, k) in RANGED.items()}
        if "central" in value:
            out[name] = value[end(None, label[(name, None)])]
        else:
            new = dict(value)
            for k, v in value.items():
                if isinstance(v, dict) and "central" in v:
                    lab = label.get((name, k)) or label[(name, "*")]
                    new[k] = v[end(k, lab)]
            out[name] = new
    return out


def load(proc: Path, cfg: dict) -> dict[str, dict]:
    """Trucks and fuel for each pilot, from the model."""
    master = pd.read_csv(proc / "site_master_2024-25.csv").set_index("facility")
    fleet = pd.read_csv(proc / "site_fleet_2024-25.csv")
    links = pd.read_csv(proc / "network_deliveries_2026.csv")
    out = {}
    for key, p in cfg["pilots"].items():
        if p.get("network"):
            n = links[~links.long_haul & links.round_trip_km.lt(cfg["city_round_trip_km"])]
            q = {"trucks": float(n.trucks_busy.sum()), "ml": float(n.diesel_kl_central.sum() / 1000),
                 "km": float(n.truck_km_per_year.sum()),
                 "within": n.truck_km_per_year.groupby(n.round_trip_km).sum()}
        else:
            t = fleet[fleet.facility.eq(p["facility"]) & fleet.type.eq("haul_trucks")].central
            q = {"trucks": float(t.sum()),
                 "ml": float(master.diesel_ml[p["facility"]]) * cfg["truck_share"]}
        out[key] = {**p, **q}
    return out


def build_truck(p: dict, v: dict, t_per_litre: float) -> tuple[Truck, object, int, float]:
    """The truck, its battery price path, the year it can be bought, and the share it suits."""
    litres = p["ml"] * 1e6 / p["trucks"]
    rate = v["hurdle_rate"][p["buyer"]]
    power = v["electricity_price"][p["power"]]
    lost = v["lost_output"]
    if p.get("network"):
        r, c = v["road_truck_running"], v["road_truck_price"]
        km = p["km"] / p["trucks"]
        truck = Truck(litres, km * r["kwh_per_km"], c["diesel"], km * r["maintenance_per_km"] / 1e6,
                      r["maintenance_saving"], 0.0, r["charger"], r["extra_trucks"], r["life"],
                      rate, t_per_litre, power, lost["range"] * lost["moves"]["city_stores"]["value"]
                      * lost["moves"]["city_stores"]["battery"] / 1000)
        suits = float(p["within"][p["within"].index <= r["range_km"]].sum() / p["within"].sum())

        def price(year, voucher=0.0):
            extra = c["premium"] * (1 - c["premium_fall"]) ** max(0, year - 2027)
            return c["diesel"] + extra * (1 - voucher)
        return truck, price, r["available"], suits
    m = v["haul_maintenance"]
    hours = litres / m["litres_per_hour"]
    truck = Truck(litres, litres * v["haul_kwh_per_litre"], v["haul_truck_price_diesel"],
                  hours * m["diesel_per_hour"] / 1e6, m["saving"], v["haul_battery_wear"],
                  v["haul_charging"], v["haul_extra_trucks"], v["haul_truck_life"], rate,
                  t_per_litre, power,
                  lost["range"] * lost["haul_days"]["battery"] * lost["haul_value"][p["mineral"]] / 1000)

    def price(year, voucher=0.0):
        return v["haul_truck_price_battery"] * (1 - v["haul_truck_price_battery_fall"]) \
            ** (year - 2026)
    return truck, price, v["battery_truck_available"], 1.0


def prices(p: dict, v: dict, run: dict, policy: dict, group_ml: dict) -> tuple:
    """Fuel and carbon price paths for this pilot under this policy."""
    credit = policy["credit"]["on_road" if p.get("network") else "off_road"]
    cap = run.get("mining_credit_cap_m")
    # Above the cap, one litre more or less changes nothing in credits, so the credit stops counting.
    over = cap is not None and not p.get("network") \
        and group_ml[p["group"]] * policy["credit"]["off_road"] > cap
    c = v["carbon_price"]

    def fuel(year):
        return v["diesel_price"] - (0.0 if over and year >= run["from"] else credit)

    def carbon(year):
        if not p["safeguard"]:
            return 0.0
        market = min(c["cap"], c["start"] * (1 + c["growth"]) ** (year - 2026))
        return c["cap"] if run.get("carbon_at_cap") and year >= run["from"] else market
    return fuel, carbon, over


def simulate(p: dict, v: dict, run: dict, policy: dict, group_ml: dict, a: dict,
             start: int, end: int) -> pd.DataFrame:
    t = sum(a["emission_factors"][OFFROAD].values()) * a["diesel_gj_per_kl"] / 1e6
    truck, price, available, suits = build_truck(p, v, t)
    fuel, carbon, over = prices(p, v, run, policy, group_ml)
    share = run.get("voucher_share", 0.0) if p.get("network") else 0.0

    def paid(year):
        return price(year, share if year >= run.get("from", 9999) else 0.0)
    d = engine.run({**p, "available": available, "suitable": suits}, truck, paid, fuel, carbon,
                   v["choice"], start, end)
    d["t_co2e"] = d.diesel_ml * 1e6 * t
    d["credits_lost"] = over
    d["on_sale"] = d.year.ge(available)
    return d


def group_fuel(proc: Path, groups: dict[str, str]) -> dict[str, float]:
    m = pd.read_csv(proc / "site_master_2024-25.csv")
    who = m.responsible_emitter.fillna("").str.upper()
    return {g: float(m[who.str.contains(pat, regex=False)].diesel_ml.sum())
            for g, pat in groups.items()}


def breakdown(p: dict, v: dict, run: dict, policy: dict, group_ml: dict, a: dict,
              year: int) -> pd.DataFrame:
    """Cost parts for one truck's work, for a purchase in one year."""
    t = sum(a["emission_factors"][OFFROAD].values()) * a["diesel_gj_per_kl"] / 1e6
    truck, price, _, _ = build_truck(p, v, t)
    fuel, carbon, _ = prices(p, v, run, policy, group_ml)
    both = (("Diesel", truck.diesel(year, fuel, carbon)), ("Battery", truck.battery(price(year), p["last_year"] - year + 1)))
    return pd.DataFrame([{"option": n, "part": k, "a_m": x} for n, c in both
                         for k, x in c.items()])


def draw(register: dict, rng: np.random.Generator) -> dict:
    """One random set of inputs. Each ranged input is drawn on its own from a triangle between its
    low, central and high values. Electricity prices and hurdle rates move together across places."""
    out = {}
    for name, item in register.items():
        value = item["value"]
        if item.get("helps_battery") is None or not used(name):
            out[name] = value
        elif "central" in value:
            out[name] = triangle(value, rng.random())
        else:
            u, new = rng.random(), dict(value)
            for k, v in value.items():
                if isinstance(v, dict) and "central" in v:
                    new[k] = triangle(v, u if name in TOGETHER else rng.random())
            out[name] = new
    out["battery_truck_available"] = round(out["battery_truck_available"])
    return out


def triangle(v: dict, u: float) -> float:
    lo, mid, hi = v["low"], v["central"], v["high"]
    cut = (mid - lo) / (hi - lo)
    if u < cut:
        return lo + (u * (hi - lo) * (mid - lo)) ** 0.5
    return hi - ((1 - u) * (hi - lo) * (hi - mid)) ** 0.5


def ranges(pilots: dict, register: dict, policy: dict, group_ml: dict, a: dict, cfg: dict,
           seed: int = 1) -> pd.DataFrame:
    """10th, 50th and 90th percentile and average battery share by year. Every policy sees the same
    draws, so differences between them come from the policy."""
    rng = np.random.default_rng(seed)
    sets = [draw(register, rng) for _ in range(cfg["draws"])]
    rows = []
    for key, p in pilots.items():
        for r, run in policy["runs"].items():
            s = np.array([simulate(p, v, run, policy, group_ml, a, cfg["start"], cfg["end"])
                          .battery_share.to_numpy() for v in sets])
            q = np.percentile(s, [10, 50, 90], axis=0)
            rows.append(pd.DataFrame({
                "pilot": key, "run": r, "year": range(cfg["start"], cfg["end"] + 1),
                "p10": q[0], "p50": q[1], "p90": q[2], "mean": s.mean(axis=0)}))
    return pd.concat(rows, ignore_index=True)


def sensitivity(p: dict, register: dict, policy: dict, group_ml: dict, a: dict, cfg: dict,
                year: int = 2040) -> pd.DataFrame:
    """Battery share in one year, and the cost gap in the comparison year, with one input at a time
    at its end for and against battery trucks. Inputs that change nothing are left out."""
    rows = []
    for label in RANGED:
        row = {"input": label}
        for side in ("against", "for"):
            d = simulate(p, pick(register, {label: side}), policy["runs"]["current"], policy,
                         group_ml, a, cfg["start"], cfg["end"]).set_index("year")
            y = cfg["compare_year"]
            row[f"share_{side}"] = d.battery_share[year]
            row[f"gap_{side}"] = d.cost_battery[y] / d.cost_diesel[y] - 1
        rows.append(row)
    out = pd.DataFrame(rows)
    out["swing"] = (out.gap_against - out.gap_for).abs()
    moved = out.swing.gt(1e-6) | (out.share_for - out.share_against).abs().gt(1e-6)
    return out[moved].sort_values("swing", ascending=False)


def break_even(p: dict, register: dict, policy: dict, group_ml: dict, a: dict, year: int) -> dict:
    """What one price would have to be, alone, for the two trucks to cost the same."""
    v = pick(register, {})
    b = breakdown(p, v, policy["runs"]["current"], policy, group_ml, a, year)
    c = b.pivot(index="part", columns="option", values="a_m")
    gap = float(c.Battery.sum() - c.Diesel.sum())
    t = sum(a["emission_factors"][OFFROAD].values()) * a["diesel_gj_per_kl"] / 1e6
    truck, price, _, _ = build_truck(p, v, t)
    now = c.Diesel["carbon"] / (truck.litres * t) * 1e6
    return {"gap_a_m": gap, "now_diesel_price": v["diesel_price"],
            "now_electricity_price": truck.power, "now_battery_truck_price": price(year),
            "now_carbon_price": now if p["safeguard"] else None,
            "diesel_price": v["diesel_price"] + gap * 1e6 / truck.litres,
            "electricity_price": truck.power - gap * 1e9 / truck.kwh,
            "battery_truck_price": price(year) * (1 - gap / float(c.Battery["truck"])),
            "carbon_price": now + gap * 1e6 / (truck.litres * t) if p["safeguard"] else None}


def summary(p: dict, d: pd.DataFrame, base: pd.DataFrame, run: dict, policy: dict) -> dict:
    """Headline numbers for one pilot and policy against current settings."""
    s = d.set_index("year")
    half = s.index[s.battery_share.ge(0.5)]
    cheaper = s.index[s.cost_battery.lt(s.cost_diesel) & s.on_sale]
    cut = float((base.t_co2e - d.t_co2e).sum())
    rate = policy["credit"]["on_road" if p.get("network") else "off_road"]
    late = d.year.ge(run.get("from", 9999))
    paid = d.diesel_ml * rate * np.where(d.credits_lost & late, 0.0, 1.0)
    return {"share_2035": s.battery_share[2035], "share_2040": s.battery_share[2040],
            "share_2050": s.battery_share[2050],
            "half_year": int(half[0]) if len(half) else None,
            "cheaper_year": int(cheaper[0]) if len(cheaper) else None,
            "diesel_ml_total": float(d.diesel_ml.sum()), "cut_t": cut,
            "credits_a_m": float(paid.sum()),
            "credits_change_a_m": float(paid.sum() - (base.diesel_ml * rate).sum()),
            "power_gwh_2050": float(s.power_gwh[2050]), "gap_2031": float(
                s.cost_battery[2031] / s.cost_diesel[2031] - 1)}
