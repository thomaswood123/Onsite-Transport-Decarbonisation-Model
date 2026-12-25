"""Steps behind the two commands in __main__."""
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from onsite.economy import business_fleet, machines, networks, offroad, premises, road_fleet
from onsite.economy.roads import Roads
from onsite.energy.fingerprint import OFFROAD
from onsite.fleet import convert, estimate
from onsite.ingest import kiln, npi, overture
from onsite.ingest.safeguard import load
from onsite.outputs import archetypes as moves
from onsite.outputs import companies
from onsite.outputs import dashboard as board
from onsite.policy import macc as abatement
from onsite.policy import mines as fleetwide
from onsite.policy import settings, transition
from onsite.reconcile import ledger
from onsite.sites import closure, crosswalk, diesel, locate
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


def fixed_share(root: Path) -> pd.Series:
    """Share of a site's diesel that generators and other fixed plant burn, where a source says so."""
    return pd.read_csv(root / config("paths")["evidence"]["fixed_diesel"]).set_index("site_id").share


def truck_size(root: Path) -> pd.Series:
    return pd.read_csv(root / config("paths")["evidence"]["truck_size"]).set_index("site_id").payload_t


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
    check_names(ev.facility[ev.basis.ne("company_table")], out.facility, "evidence")
    fleet, cal = estimate.build(out, ev, a, fixed_share(root))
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
    counts = premises.business_counts(root / raw["business_counts"])
    p, check = add_overture(p, root, a, r, counts)
    p["named_site_id"] = premises.link_named(
        p, pd.read_csv(dest / "site_master_2024-25.csv", dtype={"anzsic": str}),
        **a["same_named_site"])
    p["network"] = p.site_id.map(s.set_index("site_id").network)
    cov = premises.coverage(p, counts, r["home_based_small"])
    blocks = pd.read_parquet(root / raw["mesh_blocks"])
    blocks["sa2_code"] = blocks.sa2_code.astype(str)
    keep = ["site_id", "name", "brand", "operator", "division", "tag", "area_sqm", "latitude",
            "longitude", "sa2_code", "named_site_id", "network", "source", "dataset",
            "in_both", "confidence"]
    p = p[keep].sort_values(["source", "sa2_code", "division"])  # sorted and trimmed to stay small
    p = p.astype({"confidence": "float32", "area_sqm": "float32"})
    p[["latitude", "longitude"]] = p[["latitude", "longitude"]].round(5)
    tables = {"network_stores_2026": s, "network_deliveries_2026": d,
              "network_centres_2026": networks.by_centre(dcs, d),
              "premises_mapped_2026": p, "premises_coverage_2026": cov,
              "premises_statistical_2026": premises.place(cov, blocks, r), **check}
    for name, t in tables.items():
        if len(t) > 50_000:
            t.to_parquet(dest / f"{name}.parquet", index=False, compression="zstd",
                         compression_level=19)
        else:
            t.round(3).to_csv(dest / f"{name}.csv", index=False)
    print(f"{len(s)} stores; {len(p)} mapped premises, {p.named_site_id.notna().sum()} at named "
          f"sites; {tables['premises_statistical_2026'].businesses.sum()} placed statistically")
    return tables


def add_overture(p: pd.DataFrame, root: Path, a: dict, r: dict,
                 counts: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Adds Overture Maps places to the OpenStreetMap ones. Without the file, nothing changes."""
    paths, s = config("paths"), a["overture"]
    folder = root / paths["raw"]["overture"]
    if not folder.exists() or not list(folder.glob("*.parquet")):
        print("No Overture Maps file, so premises come from OpenStreetMap alone")
        return p.assign(source="OpenStreetMap", dataset=None, in_both=False, confidence=np.nan), {}
    path = overture.find(folder)
    rules = config("overture")
    every = overture.classify(overture.read(path), rules)
    every["osm_match"] = overture.match(every.assign(name=every.name.fillna("")), p,
                                        s["same_name_km"], s["similar_km"])
    bands = overture.by_confidence(every).reset_index().astype({"confidence": str})
    o = overture.usable(every, s["min_confidence"])
    o = overture.repeats(o[o.division.ne("none")], a["same_place_km"])
    o["site_id"] = "OVT-" + o.overture_id.astype(str)
    o = locate.add_sa2(o, root / paths["raw"]["sa2_boundaries"])
    o = o[o.sa2_code.notna()].reset_index(drop=True)
    home = overture.likely_home(o, p, rules, s["home_km"]) & o.osm_match.isna()
    hidden = o[home].groupby(["sa2_code", "division"]).size().rename("businesses").reset_index()
    print(f"Overture Maps {overture.release(path) or path.name}: {len(every)} places, {len(o)} "
          f"usable, {o.osm_match.notna().sum()} already on OpenStreetMap, {home.sum()} probably "
          f"at homes and kept as area counts")
    print("Categories without their own rule:", overture.unmatched(o).to_string(), sep="\n")
    both = overture.combine(p, o[~home])
    limit = premises.coverage(both, counts, r["home_based_small"])
    keep = overture.balance(both, limit, rules)
    left = both[~keep].groupby(["sa2_code", "division"]).size().rename("places").reset_index()
    print(f"{keep.sum() - len(p)} added; {(~keep).sum()} left out as beyond the official count "
          f"or poorly supported")
    return both[keep].reset_index(drop=True), {
        "overture_left_out_2026": left, "overture_confidence_check": bands,
        "overture_home_counts_2026": hidden}


def vehicles(root: Path) -> dict[str, pd.DataFrame]:
    """Vehicles at every site with diesel, and road vehicles to 2051."""
    paths, a, rules = config("paths"), assumptions(), config("fleet_rules")
    raw, ev_paths, dest = paths["raw"], paths["evidence"], root / paths["processed_dir"]
    m = pd.read_csv(dest / "site_master_2024-25.csv", dtype={"anzsic": str,
                                                             "npi_facility_ids": str})
    done = pd.read_csv(dest / "site_fleet_2024-25.csv")
    ev = pd.read_csv(root / ev_paths["fleet_other"])
    check_names(ev.facility, m.facility, "fleet_evidence_other")
    f = pd.read_csv(root / raw["npi_folder"] / "facilities.csv", encoding="utf-8-sig",
                    low_memory=False).drop_duplicates("facility_id")
    acts = f.set_index(f.facility_id.astype(str)).main_activities.fillna("")
    m["main_activities"] = [" ".join(acts.get(i, "") for i in ids.split(";"))
                            for ids in m.npi_facility_ids.fillna("")]
    # Olympic Dam's gas data reads as rail or road diesel, but it has no railway.
    extra = m.mine_type.eq("underground_or_mixed") & m.road_rail_ml.gt(0) & ~m.diesel_ml.gt(0)
    for c in ("diesel_ml", "diesel_ml_low", "diesel_ml_high"):
        m.loc[extra, c] = m.loc[extra, "road_rail_ml"]
    for c in ("diesel_ml", "diesel_ml_low", "diesel_ml_high"):
        m[c] *= 1 - m.site_id.map(fixed_share(root)).fillna(0.0)
    rest = m[~m.site_id.isin(done.site_id) & m.diesel_ml.gt(0)]
    ml = m.drop_duplicates("facility").set_index("facility").diesel_ml
    cal = pd.read_csv(dest / "fleet_calibration.csv")
    rule = {"low": cal.ml_per_truck.min(), "central": cal.ml.sum() / cal["count"].sum(),
            "high": cal.ml_per_truck.max()}
    ref = rules["underground"]["reference_site"]
    tanami = ev[ev.facility.eq(ref)].set_index("type")["count"].to_dict()
    est, cls = convert.estimate(rest, rules, rule, ml[rules["truck_curve"]["large"]["site"]],
                                ml[ref], tanami)
    ids = m.drop_duplicates("facility").set_index("facility").site_id.to_dict()
    counted = convert.apply_counts(est, ev, ids, a["count_margin"])

    census = pd.read_parquet(root / raw["vehicle_census"])
    base = road_fleet.census_by_sa2(census, pd.read_parquet(root / raw["postcode_weights"]))
    road = road_fleet.project(base, pd.read_csv(root / raw["recon_vehicles"]),
                              a["growth_base_year"])
    growth = road_fleet.output_index(pd.read_csv(root / raw["recon_output"], dtype={
        "category": str}), a["growth_base_year"])
    tables = {"site_vehicles_other_2024-25": counted, "site_vehicles_model_only_2024-25": est,
              "site_classes_2024-25": cls, "road_vehicles_sa2_to_2051": road,
              "industry_growth_by_state": growth}
    for name, t in tables.items():
        t.round(4).to_csv(dest / f"{name}.csv", index=False)
    print(f"{counted.site_id.nunique()} sites, {counted.central.sum():,.0f} vehicles; "
          f"{base.to_numpy().sum():,.0f} road vehicles in SA2s")
    return tables


def business(root: Path) -> dict[str, pd.DataFrame]:
    """Vehicles at every business premises. Needs places() and vehicles()."""
    paths, cfg, r = config("paths"), config("business_fleet"), config("premises")
    raw, dest = paths["raw"], root / paths["processed_dir"]
    prem = pd.read_parquet(dest / "premises_mapped_2026.parquet").reset_index(drop=True)
    stat = pd.read_parquet(dest / "premises_statistical_2026.parquet")
    cov = pd.read_parquet(dest / "premises_coverage_2026.parquet")
    sa2 = pd.read_csv(root / raw["recon_sa2"], dtype={"sa2_code": str}).set_index("sa2_code")
    census = pd.read_parquet(root / raw["vehicle_census"])

    # Trucks and forklifts already counted at named sites and for store deliveries.
    site = pd.read_csv(dest / "site_vehicles_other_2024-25.csv").merge(
        pd.read_csv(dest / "site_master_2024-25.csv")[["site_id", "state"]], on="site_id")
    held = site.groupby(["type", "state"]).central.sum()
    dc = pd.read_csv(dest / "network_deliveries_2026.csv").merge(
        pd.read_csv(dest / "network_stores_2026.csv")[["site_id", "state"]], on="site_id") \
        .groupby("state").trucks_busy.sum()
    counted = {"articulated_trucks": held["road_trains"].add(dc, fill_value=0),
               "forklifts": held["forklifts"], "tractors": held["tractors"]}

    out = business_fleet.build(
        business_fleet.class_counts(root / raw["business_classes"]), cov, prem, stat,
        sa2[list("ABCDEFGHIJKLMNOPQRS")], census, counted, cfg, r["home_based_small"])
    types = cfg["types"]
    sites = pd.concat([prem[["site_id", "name", "brand", "division", "latitude", "longitude",
                             "sa2_code", "named_site_id", "confidence", "source"]],
                       out["sites"][["kind", *types]]], axis=1)
    road = pd.read_csv(dest / "road_vehicles_sa2_to_2051.csv", dtype={"sa2_code": str})
    reg = road[road.year.eq(2026)].pivot(index="sa2_code", columns="type", values="vehicles")
    share = {t: v.get("share", 1.0) for t, v in cfg["controls"].items()}
    district = business_fleet.by_district(sites, out["blocks"], out["home"], reg, share)
    check = business_fleet.checks(out, district, config("national_controls"), cfg)
    sites = sites.astype({t: "float32" for t in types}).round({t: 2 for t in types})
    tables = {"business_vehicles_2026": sites.sort_values(["sa2_code", "division"]),
              "business_vehicles_by_area_2026": out["blocks"],
              "business_vehicles_home_based_2026": out["home"],
              "business_vehicles_by_kind_2026": out["kinds"],
              "business_vehicles_where_2026": out["where"].rename_axis("type").reset_index(),
              "business_vehicles_districts_2026": district,
              "business_vehicles_checks_2026": check}
    for name, t in tables.items():
        if len(t) > 50_000:
            t.to_parquet(dest / f"{name}.parquet", index=False, compression="zstd",
                         compression_level=19)
        else:
            t.round(4).to_csv(dest / f"{name}.csv", index=False)
    w = out["where"].loc[business_fleet.ROAD]
    print(f"{w.to_numpy().sum():,.0f} business road vehicles, {w.mapped.sum():,.0f} of them at "
          f"{len(sites):,} mapped premises")
    print(check[["check", "model", "comparison", "ratio", "test"]].round(2).to_string(index=False))
    return tables


def archetypes(root: Path) -> pd.DataFrame:
    """Transport moves and their archetypes. Needs places(), vehicles() and business()."""
    proc, cfg = root / config("paths")["processed_dir"], config("archetypes")
    folio = pd.read_csv(root / config("paths")["evidence"]["portfolio"])
    out = moves.from_files(proc, folio, config("national_controls"), cfg, config("business_fleet"),
                           fixed_share(root))
    out.round(4).to_csv(proc / "transport_moves_2026.csv", index=False)
    groups = moves.by_archetype(out, cfg)
    groups.round(4).to_csv(proc / "transport_archetypes_2026.csv", index=False)
    print(groups[["name", "vehicles", "fuel_ml", "fuel_share", "vehicle_share"]].round(3)
          .to_string(index=False))
    return out


def closures(proc: Path, start: int):
    """The table of sites that will shut, and a maker of random last years. Coal closures add up to the
    coal output path."""
    cfg, mcfg = config("closures"), config("mines")
    master = pd.read_csv(proc / "site_master_2024-25.csv", dtype={"anzsic": str})
    ends = closure.table(master, cfg, mcfg["years_left"], mcfg["mineral"], start)

    def lives(n, rng, path="central", u=None):
        return closure.last_years(ends, cfg, n, rng, start, u, path)
    return master, ends, lives, cfg["draws"]


def plug_in(proc: Path, m: pd.DataFrame, reg: dict, share: dict):
    """Saving on support machines once a large mine has converted, for any policy."""
    q = pd.read_csv(proc / "transport_moves_2026.csv").set_index("move").loc["mine_support"]
    return transition.plug_in(m, reg, config("policy"), config("transition"), q.fuel_ml * 1000 / q.vehicles,
                              1 - share["central"], fleetwide.LONG)


def mines(root: Path) -> dict[str, pd.DataFrame]:
    """The decision step on every large open-cut mine, tests against published figures, and how much
    each missing fact matters. Needs archetypes()."""
    paths, cfg, policy = config("paths"), config("mines"), config("policy")
    proc, register = root / paths["processed_dir"], {i["name"]: i for i in config("assumptions")}
    a, share = assumptions(), config("archetypes")["truck_share_surface"]
    cap = policy["runs"]["tax_cap"]["mining_credit_cap_m"]
    _, ends, lives, k = closures(proc, cfg["start"])
    m, groups = fleetwide.load(proc, cfg, policy["credit"]["off_road"], cap, ends, fixed_share(root), truck_size(root))
    at = ends.set_index("site_id").index.get_indexer(m.site_id)

    def last(n, rng):
        return lives(n, rng, u=rng.random((n, 1)))[:, at]
    runs = {k: v for k, v in policy["runs"].items() if k != "voucher"} | cfg["extra_runs"]
    support = plug_in(proc, m, register, share)
    some = lives(k, np.random.default_rng(5))[:, at]
    central = fleetwide.settle(m, None, register, share, cfg, a, some)
    draws = fleetwide.sample(m, register, share, cfg, cfg["draws"], np.random.default_rng(1), last)
    years, runs_out = fleetwide.by_year(m, central, fleetwide.settle(m, draws, register, share, cfg, a),
                                        runs, policy, cfg, support)
    refine, facts = fleetwide.value_of_facts(m, register, share, policy, cfg, a, support, last)
    refine = refine.assign(**{k: refine.input.map(lambda n, k=k: cfg["refine"][n][k])
                              for k in ("kind", "get", "where")})
    # One plain case for each mine: its middle closing date and an average owner.
    plain = fleetwide.settle(m, None, register, share, cfg, a, np.median(some, 0, keepdims=True)) \
        | {n: np.full((1, len(m)), 0.5) for n in fleetwide.HIDDEN}
    case = fleetwide.cases(m, plain, policy["runs"], policy, cfg, support, cfg["compare_year"])
    out = {"mines_years": years, "mines_groups": groups, "mines_refine": refine, "mines_cases": case,
           "mines_sites": fleetwide.by_mine(m, central, runs_out, facts, case, cfg),
           "mines_narrowed": fleetwide.narrowed(m, register, share, policy, cfg, a, support, last),
           "mines_checks": fleetwide.checks(
               m, groups, proc, pd.read_csv(root / paths["evidence"]["mining"]), cap)}
    for name, t in out.items():
        t.round(5).to_csv(proc / f"{name}.csv", index=False)
    print(years[years.year.isin([2030, 2035, 2040, 2050])].pivot(
        index="run", columns="year", values="share").round(2).to_string())
    return out


def paths(root: Path) -> dict[str, pd.DataFrame]:
    """A yearly path to 2050 for every vehicle group and named site, closures included, and the table
    SERVO and KILN share. Needs archetypes() and mines()."""
    where = config("paths")
    proc, cfg, mcfg = root / where["processed_dir"], config("transition"), config("mines")
    policy, reg = config("policy"), {i["name"]: i for i in config("assumptions")}
    arch, a = config("archetypes"), assumptions()
    share = arch["truck_share_surface"]
    other = pd.read_csv(proc / "site_vehicles_other_2024-25.csv")
    moves_ = pd.read_csv(proc / "transport_moves_2026.csv")
    first, years = cfg["start"], np.arange(cfg["start"], cfg["end"] + 1)
    master, ends, lives, many = closures(proc, first)
    credit, cap = policy["credit"]["off_road"], policy["runs"]["tax_cap"]["mining_credit_cap_m"]
    m, owners = fleetwide.load(proc, mcfg, credit, cap, ends, fixed_share(root), truck_size(root))
    s = transition.site_groups(master, pd.read_csv(proc / "site_classes_2024-25.csv"),
                               set(other[other.type.eq("road_trains")].site_id), arch, mcfg,
                               set(owners.group[owners.over_cap]), ends, fixed_share(root))
    small = s[s.move.eq("pit_haul")].ml.sum() * 1000 / other[other.type.eq("haul_trucks")].central.sum()
    g = transition.groups(s, moves_, reg, small)
    road = pd.read_csv(proc / "road_vehicles_sa2_to_2051.csv")
    grow = transition.growth(road, g.move, cfg)
    servo = transition.servo_shares(pd.read_parquet(root / where["raw"]["servo_classes"]),
                                    pd.read_parquet(root / where["raw"]["servo_years"]), cfg)
    servo_was = transition.servo_shares(pd.read_parquet(root / where["raw"]["servo_classes_before"]),
                                        pd.read_parquet(root / where["raw"]["servo_years_before"]), cfg)
    rng, n = np.random.default_rng(3), cfg["draws"]
    u = transition.draw(n, rng)
    at = ends.set_index("site_id").index.get_indexer(m.site_id)
    coal = ends.kind.isin(["thermal", "metallurgical"]).to_numpy()[at]
    last_c, last_r = lives(many, np.random.default_rng(5)), lives(n, rng, u=u["coal"])
    um = fleetwide.sample(m, reg, share, {**mcfg, "draws": n}, n, rng) | transition.link(u)
    xr = fleetwide.settle(m, um, reg, share, mcfg, a, last_r[:, at])
    support, big_g = plug_in(proc, m, reg, share), g.big.to_numpy()
    t = cfg["tonnes_per_kl"]["diesel"]
    keep = [y - first for y in cfg["ledger_years"]]
    big, still = s[s.move.eq("large_haul")].set_index("site_id").ml, s[s.move.eq("fixed")]

    def opened(last):
        ends_here = pd.DataFrame(closure.open_share(last, years), ends.site_id)
        ends_here[~ends.kind.isin(["thermal", "metallurgical", "power"]).to_numpy()] = 1.0
        one = still.site_id.map(lambda q: q in ends_here.index)
        kept = still.ml.to_numpy()[:, None] * np.where(
            one.to_numpy()[:, None], ends_here.reindex(still.site_id).fillna(1.0).to_numpy(), 1.0)
        return kept.sum(0)

    def central(run, last, reg=reg, g=g, grow=grow, servo=servo):
        size, lasting = transition.left_open(g, s, ends, last, cfg)
        h = fleetwide.simulate(m, fleetwide.settle(m, None, reg, share, mcfg, a, last[:, at]), run, policy, mcfg,
                               support)
        conv = transition.converted(h, m, s, g, True)
        o = transition.simulate(g, size.mean(0) * grow, reg, run, policy, cfg, None, lasting, servo,
                                {i: q["ready"] for i, q in conv.items()})
        total = {k: v.mean(0) for k, v in transition.haul_total(h, coal).items()}
        z = transition.costs(g, reg, run, policy, cfg)[1]
        green = z["renewable"][0][g.move.eq("mine_support").to_numpy()][0]
        fixed = transition.fixed_plant(opened(last), reg, run, years, green, z["dearer"][0, 0], credit)
        nat = transition.national(g, size.mean(0) * grow, o, total, fixed, green, t)
        # Renewable diesel at large mines costs more than the diesel already counted there.
        haul_ = nat.move.eq("large_haul")
        nat.loc[haul_, "cost_m"] += nat.renewable_ml[haul_] * nat.step[haul_].map(dict(enumerate(z["dearer"][0, 0])))
        return o, h, conv, green, nat, z, size, lasting

    size_r, _ = transition.left_open(g, s, ends, last_r, cfg)
    lasting_c = transition.left_open(g, s, ends, last_c, cfg)[1]
    fixed_r = opened(last_r)
    chance = pd.DataFrame(closure.open_share(last_c, years), ends.site_id)
    # Public money SERVO puts into highway chargers and trucks for long trips.
    spent = pd.read_parquet(root / where["raw"]["servo_years"]).groupby("scenario")[
        ["public", "truck_grant"]].sum().sum(axis=1)
    nat, rng_rows, sites, money, starts = [], [], [], [], []
    steps = settings.ladder(cfg["net_zero"])
    runs = cfg["runs"] | {"net_zero": list(steps.values())[-1] | {"name": "Net zero package"}}
    for name, run in runs.items():
        o, h, conv, green, one, z, size, _ = central(run, last_c)
        hr = fleetwide.simulate(m, xr, run, policy, mcfg, support)
        conv_r = transition.converted(hr, m, s, g, False)
        r = transition.simulate(g, size_r * grow, reg, run, policy, cfg, u, lasting_c, servo,
                                {i: q["ready"] for i, q in conv_r.items()})
        aid = {}                                    # support machines at each large mine
        for one_, more, cv, hh, mean in ((o, None, conv, h, True), (r, u, conv_r, hr, False)):
            sz = size.mean(0) * grow if mean else size_r * grow
            idle = {i: np.zeros_like(cv[i]["ready"]) for i in cv}
            never = transition.simulate(g[big_g].reset_index(drop=True), sz[..., big_g, :], reg, run, policy,
                                        cfg, more, lasting_c[big_g], None, dict(enumerate(idle.values())))
            got = transition.big_support(s, m, g, sz, one_, never, cv, hh, mean)
            aid |= got if mean else {"low": np.percentile(got["fossil_ml"], 10, axis=0),
                                     "high": np.percentile(got["fossil_ml"], 90, axis=0)}
        where_ = s[s.big].set_index("site_id").reindex(m.site_id)
        aid["group"] = g[g.big].reset_index().set_index(transition.KEY)["index"].reindex(
            pd.MultiIndex.from_frame(where_[transition.KEY])).to_numpy()
        aid["part"] = where_.ml.to_numpy() / g.ml.to_numpy()[aid["group"]]
        trucks = np.broadcast_to(xr["trucks"], xr["shape"])
        left = hr["burn"] / trucks[..., None]
        haul = {"sites": m.site_id.to_numpy(), "ml": m.site_id.map(big).to_numpy(),
                "liquid": h["diesel_ml"].mean(0), "power_gwh": h["power_gwh"].mean(0),
                "lost_m": h["lost_m"].mean(0), "electric_ml": h["electric_own_ml"].mean(0),
                "hybrid_work_ml": h["hybrid_own_ml"].mean(0), "low": np.percentile(left, 10, axis=0),
                "high": np.percentile(left, 90, axis=0)}
        nat.append(one.assign(run=name))
        moved = settings.along(run["fixed_electric"], years) if "fixed_electric" in run else np.zeros(len(years))
        still_burnt = 1 - moved
        machines = transition.haul_total(hr, coal)["liquid"] + fixed_r * still_burnt
        whole = r["emissions_kt"].sum(1) + machines * (1 - green) * t
        clean = r["renewable_ml"].sum(1) + machines * green
        # Credits kept back from capped owners: every litre above the first $35 million a group.
        rich = g.over_cap.to_numpy()
        litres = (o["fossil_ml"] + o["renewable_ml"])[0][rich].sum(0) \
            + h["diesel_ml"].mean(0)[m.over_cap.to_numpy()].sum(0)
        kept = np.maximum(0, litres * credit - owners.over_cap.sum() * cap)[run.get("from", 0) - first:] \
            if run.get("mining_credit_cap_m") else np.zeros(1)
        extra = z["dearer"][0, 0]
        if "credit_end" in run:
            kept = transition.credits_kept_back(one, run, reg, policy, years)
        works = transition.haul_total(h, coal)["works_paid_m"].mean(0).sum()
        servo_bn = spent.get(cfg["servo"].get(run.get("servo", "current"), [0, 0])[1], 0.0) / 1e9
        rest = one.groupby("step").renewable_ml.sum().to_numpy() - o["renewable_ml"][0].sum(0)
        money.append({"run": name, "public_bn": (o["voucher_m"].sum() - kept.sum() + works) / 1000 + servo_bn,
                      "fuel_bn": (o["clean_fuel_m"][0].sum() + rest @ extra) / 1000,
                      "lost_bn": one.lost_m.sum() / 1000, "cost_bn": one.cost_m.sum() / 1000,
                      "works_bn": works / 1000, "credits_bn": kept.sum() / 1000})
        lo, mid, hi = np.percentile(whole, [10, 50, 90], axis=0)
        rng_rows.append(pd.DataFrame({"run": name, "year": years, "low": lo, "median": mid, "high": hi,
                                      "fuel_low": np.percentile(clean, 10, axis=0),
                                      "fuel_high": np.percentile(clean, 90, axis=0)}))
        sites.append(transition.by_site(s, g, size.mean(0) * grow, o, r, size_r * grow, chance, haul, green,
                                        t, keep, aid, moved, reg["fixed_plant"]["value"]["kwh_per_litre"])
                     .assign(run=name))
        if name in ("current", "net_zero"):
            starts.append(fleetwide.starts(m, h, run, mcfg).assign(run=name))
        if name == "current":
            now, z_now, why = o, z, transition.why_left(g, s, m, o, h, conv, one, run, cfg)
        del r, hr
    # One change at a time, central case.
    tests = []
    for name, run in cfg["tests"].items():
        last = lives(many, np.random.default_rng(5), run["coal"]) if "coal" in run else last_c
        one = central(run, last, settings.put_back(reg, [run.get("set", {})]))[4]
        tests.append(one.groupby("step", as_index=False)[["emissions_kt", "lost_m", "power_gwh"]].sum()
                     .assign(run=name, name=run["name"]))
    tests = pd.concat(tests, ignore_index=True)
    # The net zero package, one step added at a time.
    climb = [nat[0].assign(run="current")]
    climb += [central(run, last_c)[4].assign(run=key) for key, run in steps.items()]
    climb = pd.concat(climb, ignore_index=True)
    # The package with one step left out, five years late, or with renewable diesel only at the end.
    full = runs["net_zero"]
    spare = {q["key"]: list(settings.ladder([p for p in cfg["net_zero"] if p is not q]).values())[-1]
             for q in cfg["net_zero"]} | {
                 "late": settings.later(full, 5), "fuel_late": full | {"mandate": cfg["fuel_late"]}}
    spare = pd.concat([central(run, last_c)[4].assign(run=key) for key, run in spare.items()], ignore_index=True)
    # What each correction to the model did: start from the inputs used before and correct one at a time.
    fixes, undo = [], [q["set"] for q in cfg["was"]]
    for i, key in enumerate(["before", *(q["key"] for q in cfg["was"])]):
        then = settings.put_back(reg, undo[i:])
        g_ = transition.groups(s, moves_, then, small)
        old = any(q.get("servo") == "before" for q in cfg["was"][i:])
        one = central(cfg["runs"]["current"], last_c, then, g_, transition.growth(road, g_.move, cfg),
                      servo_was if old else servo)[4]
        fixes.append(one.groupby("step", as_index=False).emissions_kt.sum().assign(run=key))
    fixes = pd.concat(fixes, ignore_index=True)
    # Emissions if no site ever shut and every vehicle kept burning what it burns today.
    held = pd.DataFrame({"move": g.move, "ml": g.ml}).join(pd.DataFrame(grow * g.ml.to_numpy()[:, None]))
    held = held.groupby("move")[list(range(len(years)))].sum()
    held.loc["large_haul"], held.loc["fixed"] = big.sum(), still.ml.sum()
    held = held.rename(columns=lambda q: q + first).rename_axis(columns="year").stack().rename("ml").reset_index()
    nat = pd.concat(nat, ignore_index=True)
    for q in (nat, tests, climb, fixes, spare):
        q["year"] = q.pop("step") + first
    site = pd.concat(sites, ignore_index=True)
    site["year"] = site.pop("step") + first
    factor = reg["transition_extras"]["value"]["load_factor"]
    table = ledger.rows(site, master, factor)
    grows = pd.DataFrame(transition.growth(road, s.move, cfg)[:, keep], s.index, cfg["ledger_years"])
    limit = grows.mul(s.ml * t * 1000, axis=0).groupby(s.site_id).sum().stack().rename("limit_t") \
        .rename_axis(["site_id", "calendar_year"]).reset_index()
    if len(bad := ledger.problems(table, limit)):
        raise ValueError(f"{bad.site_id.nunique()} sites rise above today's vehicle emissions")
    heat = kiln.by_site(master, kiln.load(root / where["raw"]["kiln"]), a["kiln_fuel"])
    table = pd.concat([table, ledger.kiln_rows(heat, master, chance, a["kiln_fuel"], factor, cfg["ledger_years"], first)],
                      ignore_index=True)
    base = pd.read_csv(proc / "site_baseline_2024-25.csv")
    fair = set(base.site_id[~base.method.eq("three_gas")]) & set(heat.site_id)
    each = site.groupby(["site_id", "run", "year"], as_index=False)[
        ["fossil_ml", "renewable_ml", "power_gwh", "emissions_t", "low_t", "high_t", "lost_m"]].sum()
    each["open"] = [chance.iloc[:, y - first].get(q, 1.0) for q, y in zip(each.site_id, each.year)]
    lines = transition.trolley(pd.read_csv(proc / "mines_sites.csv"), reg, policy, t)
    biz = [pd.read_parquet(proc / f"business_vehicles{k}_2026.parquet") for k in (
        "", "_by_area", "_home_based")]
    transition.by_area(biz, nat, ["current", "all", "net_zero"], cfg["ledger_years"]) \
        .to_parquet(proc / "paths_areas.parquet", index=False)
    kinds = ends.assign(size=ends["size"])[["site_id", "facility", "kind", "known", "low", "mid", "high",
                                            "size"]]
    kinds = pd.concat([kinds, chance[[4, 9, 14, 19, 24]].set_axis(
        ["open_2030", "open_2035", "open_2040", "open_2045", "open_2050"], axis=1).reset_index(drop=True)],
        axis=1)
    kinds["shut_by"] = np.round(np.median(last_c, 0)).astype(int)
    out = {"paths_costs": transition.cost_table(g, now["cost"], now["sales"], z_now, reg, cfg),
           "paths_national": nat, "paths_ranges": pd.concat(rng_rows), "paths_trolley": lines,
           "paths_tests": tests, "paths_why": why, "paths_net_zero": climb, "paths_without": spare, "paths_fixes": fixes, "paths_held": held, "site_closures": kinds,
           "paths_scorecard": transition.scorecard(nat, pd.DataFrame(money)),
           "limit_test": ledger.limit_test(table, base, chance, fair, first, a["kiln_fuel"]["margin"]),
           "power_test": ledger.power_test(table)}
    for k, v in out.items():
        v.round(5).to_csv(proc / f"{k}.csv", index=False)
    site[site.run.isin(["current", "net_zero"])][
        ["site_id", "move", "run", "year", *transition.SITE_KEYS, "emissions_t"]].round(5) \
        .to_parquet(proc / "paths_site_moves.parquet", index=False)
    pd.concat(starts).to_csv(proc / "mines_starts.csv", index=False)
    each.round(4).to_parquet(proc / "paths_sites.parquet", index=False)
    table.to_parquet(proc / "site_ledger.parquet", index=False)
    print(nat.groupby(["run", "year"]).emissions_kt.sum().unstack()[cfg["ledger_years"]].div(1000)
          .round(1).to_string())
    print(tests.pivot(index="run", columns="year", values="emissions_kt")[cfg["ledger_years"]].div(1000)
          .round(1).to_string())
    print(climb.groupby(["run", "year"], sort=False).emissions_kt.sum().unstack()[cfg["ledger_years"]].div(1000)
          .round(1).to_string())
    print(fixes.pivot(index="run", columns="year", values="emissions_kt")[cfg["ledger_years"]].div(1000)
          .round(1).to_string())
    return out | {"sites": each, "ledger": table}


def macc(root: Path) -> dict[str, pd.DataFrame]:
    """Abatement cost of each option at each named site, and the cost curve. Needs archetypes() and mines()."""
    where, cfg = config("paths"), config("macc")
    proc, reg, policy = root / where["processed_dir"], {i["name"]: i for i in config("assumptions")}, config("policy")
    acfg, mcfg, tcfg = config("archetypes"), config("mines"), config("transition")
    other = pd.read_csv(proc / "site_vehicles_other_2024-25.csv")
    master, ends, lives, many = closures(proc, tcfg["start"])
    cap = policy["runs"]["tax_cap"]["mining_credit_cap_m"]
    m, owners = fleetwide.load(proc, mcfg, policy["credit"]["off_road"], cap, ends, fixed_share(root), truck_size(root))
    s = transition.site_groups(master, pd.read_csv(proc / "site_classes_2024-25.csv"),
                               set(other[other.type.eq("road_trains")].site_id), acfg, mcfg,
                               set(owners.group[owners.over_cap]), ends, fixed_share(root))
    last = pd.Series(np.median(lives(many, np.random.default_rng(5)), 0), ends.site_id)
    known = pd.read_csv(root / where["evidence"]["site_power"])
    moves_ = pd.read_csv(proc / "transport_moves_2026.csv").set_index("move")
    usual = moves_.fuel_ml * 1000 / moves_.vehicles
    usual["pit_haul"] = s[s.move.eq("pit_haul")].ml.sum() * 1000 / other[other.type.eq("haul_trucks")].central.sum()
    work = abatement.work(s, m, last, reg, cfg, usual)
    x = abatement.Inputs(reg, policy)
    wa = {r.site_id: fleetwide.power_region(r, mcfg) for r in master.itertuples() if r.state == "WA"
          or r.site_id in set(m.site_id)}
    sites = master[master.site_id.isin(work.site_id)]
    supply = abatement.site_supply(sites, known, x, wa)
    years = list(range(cfg["years"]["first"], cfg["years"]["last"] + 1))
    # A second pass holds every site open, so that the average cost of each way of cutting moves only with prices and grids.
    got, still_open = [], []
    for name, price in cfg["diesel"].items():
        y = x if price is None else abatement.Inputs(
            abatement.changed(reg, {"set": {"diesel_price": {"central": price}}}), policy)
        got.append([t.assign(at_price=name) for t in abatement.table(work, supply, y, years, least=cfg["least_net"])])
        still_open.append(abatement.table(work.assign(last_year=9999), supply, y, years, least=cfg["least_net"])[0].assign(at_price=name))
    all_every, all_steps = (pd.concat(t, ignore_index=True) for t in zip(*got))
    all_steps.to_parquet(proc / "macc_steps.parquet", index=False)
    base = all_every[all_every.at_price.eq("base")].drop(columns="at_price")
    abatement.fuel_parity(base, x.v["diesel_price"]["central"]).round(4).to_csv(proc / "macc_parity.csv", index=False)
    names = config("companies")
    who = {r.site_id: next(iter(companies.company(r.responsible_emitter, r.site_id, mcfg, names))) for r in sites.itertuples()}
    abatement.by_way(pd.concat(still_open), pd.Series(who), cfg["least_net"]).to_parquet(proc / "macc_ways.parquet", index=False)
    every, steps = (t[t.at_price.eq("base") & t.year.isin(cfg["table_years"])].drop(columns="at_price") for t in (all_every, all_steps))
    tests = abatement.tests(work, sites, known, wa, reg, policy, cfg)
    power = pd.DataFrame([{"site_id": k, **{q: v[q] for q in ("supply", "price", "found")},
                           **{f"ef_{y}": abatement.between(v["ef"], y) for y in (2026, 2030, 2035, 2040)}}
                          for k, v in supply.items()])
    out = {"macc_options": every, "macc_steps": abatement.stacked_all(steps), "macc_work": work,
           "macc_power": power, "macc_tests": tests, "macc_outlook": abatement.outlook(x, years), "macc_fuel": abatement.fuel_years(x, years),
           "macc_company": pd.DataFrame(who.items(), columns=["site_id", "company"])}
    for name, t in out.items():
        t.round(4).to_csv(proc / f"{name}.csv", index=False)
    q = steps[steps.year.eq(cfg["main_year"])]
    print(q.groupby(["view", "option"]).step_kt.sum().unstack(0).round(0).to_string())
    return out


def dashboard(root: Path) -> dict:
    """Tables for the dashboard. Needs every other step."""
    tables = board.build(root, config("paths"), assumptions(), config("national_controls"),
                         config("business_fleet"), config("transition"), YEAR,
                         config("mines"), config("companies"), config("macc"))
    code = Path(board.__file__).read_text(encoding="utf-8")
    board.write(tables, root / config("paths")["outputs_dir"] / "dashboard", code)
    print({k: len(v) for k, v in tables.items()})
    return tables
