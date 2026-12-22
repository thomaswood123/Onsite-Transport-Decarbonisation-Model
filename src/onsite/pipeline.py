"""Steps behind the two commands in __main__."""
from pathlib import Path

import pandas as pd
import yaml

from onsite.economy import machines, networks, offroad, premises
from onsite.economy.roads import Roads
from onsite.energy.fingerprint import OFFROAD
from onsite.fleet import estimate
from onsite.ingest import npi
from onsite.ingest.safeguard import load
from onsite.outputs import dashboard as board
from onsite.sites import crosswalk, diesel, locate
from onsite.sites.baseline import build

ROOT = Path(__file__).resolve().parents[2]
YEAR = "2024/2025"


def config(name: str):
    return yaml.safe_load((ROOT / "config" / f"{name}.yaml").read_text(encoding="utf-8"))


def assumptions() -> dict:
    return {i["name"]: i["value"] for i in config("assumptions")}


def check_names(names, known, what: str) -> None:
    if missing := set(names) - set(known):
        raise ValueError(f"{what} names not in the facility table: {missing}")


def baseline(root: Path) -> pd.DataFrame:
    """Safeguard sites: diesel, then fleet."""
    paths, a, ug = config("paths"), assumptions(), set(config("underground"))
    sites = load(root / paths["raw"]["safeguard_facilities"])
    check_names(ug, sites.facility, "underground.yaml")
    out = build(sites, a, ug)
    dest = root / paths["processed_dir"]
    dest.mkdir(parents=True, exist_ok=True)
    out.round(3).to_csv(dest / "site_baseline_2024-25.csv", index=False)
    ev = pd.read_csv(root / paths["evidence"]["fleet"])
    check_names(ev.facility, out.facility, "evidence")
    fleet, cal = estimate.build(out, ev, a)
    fleet.to_csv(dest / "site_fleet_2024-25.csv", index=False)
    cal["sites"][["facility", "count", "ml", "ml_per_truck", "loo_count", "loo_error"]] \
        .round(3).to_csv(dest / "fleet_calibration.csv", index=False)
    print(f"{len(out)} Safeguard facilities; ML per haul truck "
          f"{cal['low']:.2f} / {cal['central']:.2f} / {cal['high']:.2f}")
    return out


def literature_checks(sites: pd.DataFrame, checks: pd.DataFrame) -> pd.DataFrame:
    """Modelled diesel (off-road, road and rail) against published figures."""
    ml = sites.assign(t=sites.offroad_ml.fillna(0) + sites.road_rail_ml.fillna(0)) \
        .groupby("facility").t.sum()
    c = checks.copy()
    for f in c.facilities:
        check_names(f.split(";"), ml.index, "literature_checks")
    c["modelled_ml"] = [ml[f.split(";")].sum() for f in c.facilities]
    c["gap"] = c.modelled_ml / c.published_ml - 1
    return c


def economy(root: Path) -> dict[str, pd.DataFrame]:
    """All inventory sites, then everything else by SA2."""
    paths, a, c = config("paths"), assumptions(), config("national_controls")
    dest = root / paths["processed_dir"]
    sites = baseline(root)
    inv = npi.load(root / paths["raw"]["npi_folder"], YEAR)
    ov = config("npi_overrides")
    check_names([n for part in ov.values() for n in part], sites.facility, "npi_overrides")
    cross = crosswalk.build(sites, inv, ov)
    cal = diesel.calibrate(sites, inv, cross)
    q = a["nox_factor_percentiles"]
    factor = {k: float(cal.nox_t_per_ml.quantile(v)) for k, v in q.items()}
    ef = sum(a["emission_factors"][OFFROAD].values())
    cap = a["safeguard_threshold_t"] / (ef * a["diesel_gj_per_kl"])
    master = diesel.combine(sites, diesel.npi_diesel(inv, factor, a["diesel_pm25_to_nox_band"]),
                            cross, a["gas_method_margin"], cap)
    master = locate.add_sa2(master, root / paths["raw"]["sa2_boundaries"])
    sec = c["sectors"]
    rem = offroad.remainder(master, c["offroad_diesel_ml_fy2024"], sec)
    sa2 = pd.read_csv(root / paths["raw"]["recon_sa2"])
    out = offroad.spread(rem, sa2, sec) \
        .merge(offroad.road_own_account(sa2, c["own_account_road_pj"], sec), on="sa2_code")
    keep = ["sa2_code", "sa4_name", "population", "cars", "light_commercials", "rigid_trucks",
            "articulated_trucks", "buses", "light_commercial_mkm", "rigid_mkm",
            "articulated_mkm", "bus_mkm", "road_petrol_kl", "road_diesel_kl",
            "road_freight_loaded_kt"]
    out = out.merge(sa2[keep], on="sa2_code")
    m = pd.read_csv(root / paths["evidence"]["machines"])
    m["ml_per_year"] = machines.annual_ml(m, a["diesel_litres_per_kwh"])
    tables = {"site_master_2024-25": master, "cer_npi_crosswalk": cross,
              "nox_calibration": cal, "offroad_closure_by_state": rem,
              "sa2_activity_2025": out, "offroad_machines": m,
              "literature_checks": literature_checks(
                  sites, pd.read_csv(root / paths["evidence"]["literature"]))}
    for name, t in tables.items():
        t.round(4).to_csv(dest / f"{name}.csv", index=False)
    print(f"NOx factor t/ML {factor}; {len(master)} sites; cap {cap:.1f} ML")
    return tables


def places(root: Path) -> dict[str, pd.DataFrame]:
    """Store deliveries and every other place of business. Needs site_master from economy()."""
    paths, a, r = config("paths"), assumptions(), config("premises")
    raw, dest, sd = paths["raw"], root / paths["processed_dir"], a["store_deliveries"]
    bounds = root / raw["sa2_boundaries"]
    osm = pd.read_parquet(root / raw["places"])

    s = networks.stores(osm, config("networks"), sd["same_store_km"])
    s = locate.add_sa2(s, bounds)
    s["state"] = locate.state_of(s.sa2_code)
    dcs = pd.read_csv(root / paths["evidence"]["centres"])
    roads = Roads.load(root / raw["roads"], a["road_speeds_kmh"])
    net = pd.read_csv(root / paths["evidence"]["networks"])
    trips = float(net[net.measure.str.contains("distribution centre to store")].value.iloc[0])
    d = networks.deliveries(s, networks.assign(s, dcs, roads, sd), trips, sd)

    p = premises.merge_repeats(premises.classify(osm, r), a["same_place_km"])
    p = p.rename(columns={"lat": "latitude", "lon": "longitude"})
    p["site_id"] = "OSM-" + p.osm_id.astype(str)
    p = locate.add_sa2(p, bounds)
    p["named_site_id"] = premises.link_named(
        p, pd.read_csv(dest / "site_master_2024-25.csv", dtype={"anzsic": str}),
        **a["same_named_site"])
    p["network"] = p.site_id.map(s.set_index("site_id").network)
    cov = premises.coverage(p, premises.business_counts(root / raw["business_counts"]),
                            r["home_based_small"])
    blocks = pd.read_parquet(root / raw["mesh_blocks"])
    blocks["sa2_code"] = blocks.sa2_code.astype(str)
    keep = ["site_id", "name", "brand", "operator", "division", "tag", "area_sqm", "latitude",
            "longitude", "sa2_code", "sa2_name", "named_site_id", "network"]
    tables = {"network_stores_2026": s, "network_deliveries_2026": d,
              "network_centres_2026": networks.by_centre(dcs, d),
              "premises_mapped_2026": p[keep], "premises_coverage_2026": cov,
              "premises_statistical_2026": premises.place(cov, blocks, r)}
    for name, t in tables.items():
        if len(t) > 50_000:
            t.to_parquet(dest / f"{name}.parquet", index=False)
        else:
            t.round(3).to_csv(dest / f"{name}.csv", index=False)
    print(f"{len(s)} stores; {len(p)} mapped premises, {p.named_site_id.notna().sum()} at named "
          f"sites; {tables['premises_statistical_2026'].businesses.sum()} placed statistically")
    return tables


def dashboard(root: Path) -> dict:
    """Tables for the dashboard. Needs economy() and places() to have run."""
    tables = board.build(root, config("paths"), assumptions(), config("national_controls"), YEAR)
    code = Path(board.__file__).read_text(encoding="utf-8")
    board.write(tables, root / config("paths")["outputs_dir"] / "dashboard", code)
    print({k: len(v) for k, v in tables.items()})
    return tables
