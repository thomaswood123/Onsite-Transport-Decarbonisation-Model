"""Tables behind the dashboard: every site, its vehicles, its ranked sources and the checks."""
from __future__ import annotations

import json
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely

from onsite.energy.fingerprint import OFFROAD
from onsite.ingest import kiln as kiln_in
from onsite.ingest import npi
from onsite.outputs import companies, macc
from onsite.policy import fuel as clean_price
from onsite.policy import transition
from onsite.reconcile import ceiling
from onsite.sites import locate

ALBERS = "EPSG:3577"
PLANT = {"haul_trucks": "Haul trucks", "dozers": "Dozers",
         "excavators": "Excavators and shovels", "graders": "Graders",
         "wheel_loaders": "Wheel loaders", "water_carts": "Water carts", "drills": "Drills",
         "service_trucks": "Service trucks", "locomotives": "Locomotives",
         "delivery_trucks": "Store delivery trucks", "road_trains": "Road train prime movers",
         "passenger_trains": "Passenger trains", "ug_trucks": "Underground trucks",
         "ug_loaders": "Underground loaders", "ug_drills": "Underground drills",
         "ug_support": "Underground support vehicles", "ug_coal": "Underground coal vehicles",
         "straddle_carriers": "Straddle carriers", "forklifts": "Forklifts",
         "yard_trucks": "Yard and feed trucks", "tractors": "Tractors",
         "airport_equipment": "Airport support equipment"}
SPREAD = ["Aurizon National Transport Facility", "V/Line",
          "Pacific National National Transport Facility"]
ROAD = {"cars": "Cars", "light_commercials": "Light commercials", "rigid_trucks": "Rigid trucks",
        "articulated_trucks": "Articulated trucks", "buses": "Buses"}
GROUPS = {"Surface mining and earthmoving": [
              "haul_trucks", "dozers", "wheel_loaders", "excavators", "service_trucks", "drills",
              "water_carts", "graders"],
          "Underground mining": ["ug_support", "ug_coal", "ug_trucks", "ug_loaders", "ug_drills"],
          "Rail and road haulage": ["delivery_trucks", "locomotives", "road_trains",
                                    "passenger_trains"],
          "Factories, ports and farms": ["forklifts", "yard_trucks", "straddle_carriers",
                                         "tractors", "airport_equipment"]}
# Evidence rank for a site's vehicles, best first.
RANKS = {1: "Counted", 2: "Partly counted", 3: "Modelled", 4: "Indicative", 5: "Diesel only",
         6: "Listed only"}
CLASS_SOURCE = {
    "surface": "Gunlake Quarry and Tarrawonga for trucks; Rix's Creek, Cowal and Tarrawonga for "
               "support plant",
    "quarry": "Gunlake Quarry and Tarrawonga for trucks; Gunlake and Pacific Blue Metal for "
              "other plant",
    "underground": "Newmont Tanami", "mixed": "Surface and underground lists, half the diesel each",
    "underground_coal": "One Queensland mine during a longwall move",
    "container_port": "Patrick's four terminals and Flinders Adelaide",
    "factory": "Judgement on machine mix; hours from a 2005 inventory",
    "waste": "Judgement on machine mix; fuel an hour from an impact statement",
    "bulk_port": "Judgement only", "feedlot": "Judgement only",
    "airport": "2005 machine inventory"}
CER_URL = "https://cer.gov.au/document/baselines-and-emissions-table-2024-25"
NPI_URL = "https://data.gov.au/data/dataset/npi"
WOW_URL = "https://www.parliament.act.gov.au/__data/assets/pdf_file/0009/2072682/62.-Woolworths-Group.pdf"


def kind(r) -> str:
    if r.mine_type == "open_cut":
        return "Open-cut mine"
    if r.mine_type == "underground_or_mixed":
        return "Underground or mixed mine"
    code = str(r.anzsic)[:2]
    if str(r.anzsic)[:2] == "47":
        return "Rail"
    two = int(code) if code.isdigit() else 0
    if two in (6, 8):
        return "Other mine"
    if two == 9:
        return "Quarry"
    if two == 7:
        return "Oil and gas"
    if 11 <= two <= 25:
        return "Manufacturing"
    if 26 <= two <= 29:
        return "Power, water and waste"
    if 46 <= two <= 53:
        return "Transport and storage"
    return "Other"


def project(d: pd.DataFrame) -> pd.DataFrame:
    """Map position in km on the Australian Albers grid, y pointing down as on a screen."""
    ok = d.latitude.notna() & d.longitude.notna()
    p = gpd.GeoSeries(gpd.points_from_xy(d.longitude[ok], d.latitude[ok]), crs="EPSG:4326",
                      index=d.index[ok]).to_crs(ALBERS)
    return d.assign(x=(p.x / 1000).round(1), y=(-p.y / 1000).round(1))


def basemap(areas: gpd.GeoDataFrame) -> dict:
    """State outlines and an SA2 centre table."""
    a = areas[areas.geometry.notna() & ~areas.geometry.is_empty].to_crs(ALBERS)
    a["state"] = locate.state_of(a.SA2_CODE21)
    s = a[a.state.ne("OT")].dissolve("state").geometry
    s = pd.Series(shapely.coverage_simplify(s.to_numpy(), 4000), index=s.index)
    out = []
    for st, g in s.items():
        for poly in shapely.get_parts(g):
            if poly.area > 1.5e8:  # drop islands under 150 square km
                ring = np.asarray(poly.exterior.coords) / 1000
                out.append({"state": st, "path": "M" + "L".join(
                    f"{x:.0f},{-y:.0f}" for x, y in ring[:-1]) + "Z"})
    c = a.representative_point()
    return {"states": out, "centres": pd.DataFrame(
        {"sa2_code": a.SA2_CODE21, "x": (c.x / 1000).round(1), "y": (-c.y / 1000).round(1)})}


def sources(site: dict, ev: pd.DataFrame, checks: pd.DataFrame) -> list[dict]:
    """Every source held for one site, best first, with what it was used for."""
    rows = []

    def add(order, name, role, value="", note="", url=""):
        rows.append({"site_id": site["site_id"], "order": order, "source": name, "role": role,
                     "value": value, "note": note, "url": url})

    # Counts of several types from one document are one source.
    e = ev.assign(note=ev.note.fillna(""), label=ev.type.map(PLANT).fillna(ev.type).str.lower())
    for (basis, date, url), g in e.groupby(["basis", "date", "source"], sort=False):
        order, name, verb = {
            "whole_fleet": (1, "Published fleet count", "Sets "),
            "company_fleet": (2, "Published company fleet", "Sets "),
            "at_least": (3, "Published partial count", "Sets a minimum for ")}.get(
            basis, (2, "Planning or derived count", "Sets "))
        notes = " ".join(dict.fromkeys(n.rstrip(".") + "." for n in g.note if n))
        add(order, name, verb + ", ".join(g.label), "; ".join(
            f"{c:,.0f} {n}" for c, n in zip(g["count"], g.label)), f"{date}. {notes}", url)
    if site.get("co2_t") is not None and site.get("method") != "none":
        ml = (site.get("offroad_ml") or 0) + (site.get("road_rail_ml") or 0)
        add(4, "Safeguard gas data", "Sets diesel", f"{ml:,.1f} ML",
            "Clean Energy Regulator, 2024-25", CER_URL)
    elif site.get("co2_t") is not None:
        add(9, "Safeguard gas data", "Emissions total only", f"{site['covered_t']:,.0f} t CO2-e",
            "Other fuels or gas releases hide the diesel signal", CER_URL)
    for c in checks.itertuples():
        add(5, "Published diesel for the company", "Check only", f"{c.published_ml:,.0f} ML",
            f"{c.group}, {c.period}. Model {c.modelled_ml:,.0f} ML for the same sites", c.source)
    if site.get("nox_ml") is not None:
        used = site.get("diesel_method") == "NPI nitrogen oxides"
        add(6, "Pollutant inventory nitrogen oxides", "Sets diesel" if used else "Check only",
            f"{site['nox_ml']:,.1f} ML", "National Pollutant Inventory, 2024-25", NPI_URL)
    elif site.get("npi_facility_ids"):
        add(9, "Pollutant inventory", "Location and industry only",
            "No diesel-like nitrogen oxides reported", "", NPI_URL)
    if site.get("modelled_types"):
        add(7, "Model rules from other mines", "Sets " + site["modelled_types"], "",
            "Trucks per ML from 12 mines; other machines from 11 coal mines, or from Rio Tinto's Pilbara fleet and Boddington at metal mines")
    if site.get("site_class") in CLASS_SOURCE and site.get("indicative_types"):
        add(7, "Fleet lists at similar sites", "Sets " + site["indicative_types"], "",
            CLASS_SOURCE[site["site_class"]])
    if site.get("electricity_gwh") is not None:
        add(8, "KILN", "Check only", f"{site['electricity_gwh']:,.0f} GWh electricity",
            f"{site['heat_tj']:,.0f} TJ of heat. Electricity confidence: "
            f"{site['electricity_confidence']}")
    return sorted(rows, key=lambda r: r["order"])


def clean(d: pd.DataFrame) -> list[dict]:
    """Rows for JSON: blanks left out, numbers short."""
    out = []
    for r in d.to_dict("records"):
        row = {}
        for k, v in r.items():
            if v is None or v == "" or (isinstance(v, float) and np.isnan(v)) or v is pd.NA:
                row[k] = None
            elif isinstance(v, (float, np.floating)):
                row[k] = round(float(v), 4)
            elif isinstance(v, np.generic):
                row[k] = v.item()
            else:
                row[k] = v
        out.append(row)
    return out


def build(root: Path, paths: dict, a: dict, controls: dict, biz_cfg: dict,
          path_cfg: dict, year: str, mines_cfg: dict, owners: dict, macc_cfg: dict) -> dict[str, list | dict]:
    proc, raw = root / paths["processed_dir"], paths["raw"]
    text = {"anzsic": str, "npi_facility_ids": str, "sa2_code": str}
    m = pd.read_csv(proc / "site_master_2024-25.csv", dtype=text)
    base = pd.read_csv(proc / "site_baseline_2024-25.csv")
    fleet = pd.read_csv(proc / "site_fleet_2024-25.csv")
    ev = pd.read_csv(root / paths["evidence"]["fleet"])
    ev = ev[ev.basis.ne("company_table")]
    folio = pd.read_csv(root / paths["evidence"]["portfolio"])
    lit = pd.read_csv(proc / "literature_checks.csv")
    cent = pd.read_csv(proc / "network_centres_2026.csv")
    stores = pd.read_csv(proc / "network_stores_2026.csv", dtype=text)
    links = pd.read_csv(proc / "network_deliveries_2026.csv")
    sa2 = pd.read_csv(proc / "sa2_activity_2025.csv", dtype=text)
    cover = pd.read_parquet(proc / "premises_coverage_2026.parquet")
    prem = by_industry(cover, pd.read_parquet(proc / "premises_mapped_2026.parquet"),
                       proc / "overture_left_out_2026.csv")
    biz = business_tables(proc, biz_cfg)
    register = pd.read_csv(root / paths["evidence"]["register"])
    moves = pd.read_csv(proc / "transport_moves_2026.csv")
    archetypes = pd.read_csv(proc / "transport_archetypes_2026.csv")
    fleetwide = {n: pd.read_csv(proc / f"mines_{n}.csv") for n in (
        "years", "sites", "refine", "narrowed", "groups", "cases")}
    mine = moves.archetype.eq("site_haul") | moves.move.isin(["mine_support", "ug_crew"])
    light = moves.archetype.eq("light")
    other = pd.read_csv(proc / "site_vehicles_other_2024-25.csv")
    model_only = pd.read_csv(proc / "site_vehicles_model_only_2024-25.csv")
    classes = pd.read_csv(proc / "site_classes_2024-25.csv")
    ev_other = pd.read_csv(root / paths["evidence"]["fleet_other"])
    road_fc = pd.read_csv(proc / "road_vehicles_sa2_to_2051.csv", dtype={"sa2_code": str})
    growth = pd.read_csv(proc / "industry_growth_by_state.csv", dtype={"industry": str})
    kiln = kiln_in.by_site(m, kiln_in.load(root / raw["kiln"]), a["kiln_fuel"])
    ef = sum(a["emission_factors"][OFFROAD].values()) * a["diesel_gj_per_kl"]
    ceil = ceiling.check_sites(base, m, kiln, ef, a["kiln_fuel"]["margin"])

    # Nitrogen oxides estimate for every site, including those where another source is used.
    inv = npi.load(root / raw["npi_folder"], year)
    nox = pd.read_csv(proc / "nox_calibration.csv")
    factor = float(nox.nox_t_per_ml.median())
    ids = m.assign(npi_facility_id=m.npi_facility_ids.str.split(";")).explode("npi_facility_id")
    inv["npi_facility_id"] = inv.npi_facility_id.astype(str)
    n = ids[["site_id", "npi_facility_id"]].merge(
        inv[["npi_facility_id", "fugitive_nox_t", "fugitive_pm25_t"]], on="npi_facility_id") \
        .groupby("site_id")[["fugitive_nox_t", "fugitive_pm25_t"]].sum(min_count=1).reset_index()

    d = m.merge(base[["site_id", "covered_t", "co2_t", "ch4_t", "n2o_t", "offroad_ml", "gas_tj",
                      "method", "confidence", "fit_error"]], on="site_id", how="left") \
        .merge(n, on="site_id", how="left").merge(kiln, on="site_id", how="left") \
        .merge(ceil[["site_id", "used", "onsite_t"]], on="site_id", how="left")
    mapped = d.site_id.isin(nox.site_id) | d.diesel_method.eq("NPI nitrogen oxides")
    d["nox_ml"] = (d.fugitive_nox_t / factor).where(mapped)
    d["kind"] = [kind(r) for r in d.itertuples()]
    # Off-road diesel plus rail and site road use, where either is known.
    d["diesel_total"] = d[["diesel_ml", "road_rail_ml"]].sum(axis=1, min_count=1)

    # Vehicles in one long table: mine plant, locomotives and delivery trucks.
    part = fleet.assign(level=fleet.evidence_level).drop(columns=["evidence_level", "facility"])
    loco = folio[folio.type.eq("locomotives")].merge(
        m[["site_id", "facility"]], left_on="group", right_on="facility")
    loco = pd.DataFrame({"site_id": loco.site_id, "type": "locomotives", "low": loco["count"],
                         "central": loco["count"], "high": loco["count"], "level": "A stated"})
    dc = cent[cent.trucks_busy.notna()]
    trucks = pd.DataFrame({"site_id": "DC-" + dc.dc_id, "type": "delivery_trucks",
                           "low": np.nan, "central": dc.trucks_busy.round(), "high": np.nan,
                           "level": "D modelled"})
    more = other[["site_id", "type", "low", "central", "high", "level"]]
    veh = pd.concat([part, loco, trucks, more], ignore_index=True)
    if veh.duplicated(["site_id", "type"]).any():
        raise ValueError("a site has the same vehicle type twice")
    veh["type_name"] = veh.type.map(PLANT)
    veh["counted"] = veh.level.str.startswith(("A", "B"))
    veh["basis"] = np.select([veh.counted, veh.level.str.startswith("D")],
                             ["counted", "modelled"], "indicative")
    wide = veh.pivot(index="site_id", columns="type", values="central")
    total = veh.groupby("site_id").agg(vehicles=("central", "sum"), low=("low", "sum"),
                                       high=("high", "sum"))
    total["counted_vehicles"] = veh[veh.counted].groupby("site_id").central.sum()
    minimum = set(veh[veh.level.str.contains("minimum")].site_id)

    dcs = pd.DataFrame({
        "site_id": "DC-" + cent.dc_id, "facility": cent.network + " " + cent.dc_name,
        "responsible_emitter": cent.network, "state": cent.serves.str.split().str[0],
        "latitude": cent.latitude, "longitude": cent.longitude, "kind": "Distribution centre",
        "dc_role": cent.role, "stores": cent.stores, "trips_per_week": cent.trips_per_week,
        "median_round_trip_km": cent.median_round_trip_km, "location_basis": cent.location_basis,
        "dc_source": cent.source, "road_ml": cent.diesel_kl / 1000,
        "road_ml_low": cent.diesel_kl_low / 1000})
    g = links.groupby("site_id").agg(
        trips_per_week=("trips_per_week", "sum"), long_haul=("long_haul", "max"),
        median_round_trip_km=("round_trip_km", "mean"), dcs=("dc_id", lambda s: ";".join(
            dict.fromkeys(s))), road_kl=("diesel_kl_central", "sum"))
    st = stores.merge(g, on="site_id")
    st = pd.DataFrame({
        "site_id": st.site_id, "facility": st.network + ", " + st.sa2_name,
        "responsible_emitter": st.network, "state": st.state, "sa2_name": st.sa2_name,
        "latitude": st.latitude, "longitude": st.longitude, "kind": "Store", "dcs": st.dcs,
        "trips_per_week": st.trips_per_week, "median_round_trip_km": st.median_round_trip_km,
        "long_haul": st.long_haul, "road_ml": st.road_kl / 1000})
    allsites = pd.concat([d, dcs, st], ignore_index=True).merge(
        total.reset_index(), on="site_id", how="left").merge(
        wide.reset_index(), on="site_id", how="left")

    levels = veh.groupby("site_id")["level"].apply(set).to_dict()
    lead = veh[veh.type.isin(["haul_trucks", "locomotives", "ug_trucks", "straddle_carriers",
                              "road_trains"]) & veh.level.eq("A stated")]
    whole = set(lead.site_id)

    def rank(r) -> int:
        if r.vehicles > 0:
            if r.site_id in whole:
                return 1
            if r.counted_vehicles > 0 or r.site_id in minimum:
                return 2
            return 4 if any(x.startswith("E") for x in levels[r.site_id]) else 3
        if r.kind == "Store":
            return 3
        return 5 if r.diesel_total > 0 else 6

    allsites["rank"] = [rank(r) for r in allsites.itertuples()]
    twice = m.facility[m.facility.duplicated()]
    allsites["split_year"] = allsites.facility.isin(twice) & allsites.vehicles.gt(0)
    allsites["rank_name"] = allsites["rank"].map(RANKS)
    allsites["agreement"] = (allsites.nox_ml / allsites.offroad_ml).where(
        allsites.diesel_method.eq("CER gases") & allsites.offroad_ml.gt(0))
    k = a["diesel_to_electricity"]
    gwh = a["diesel_gj_per_kl"] / 3.6 * k["engine_efficiency"] / k["battery_chain_efficiency"]
    allsites["electrify_gwh"] = allsites.offroad_ml * gwh

    names = {k: veh[veh.level.str.startswith(k)].groupby("site_id").type_name.apply(
        lambda s: ", ".join(s).lower()) for k in "DE"}
    allsites = allsites.merge(classes, on="site_id", how="left")
    # Recon's real output for the site's industry and state, 2036 against 2026.
    g36 = growth[growth.year.eq(2036)].set_index(["region", "industry"])["index"].to_dict()
    allsites["output_2036"] = [
        g36.get((s, "0801")) if str(c) == "0801" else g36.get((s, str(c)[:2]))
        for s, c in zip(allsites.state, allsites.anzsic)]
    src = []
    full = {r["site_id"]: r for r in clean(allsites)}
    for r in full.values():
        if r["kind"] == "Store":
            continue
        if r["kind"] == "Distribution centre":
            if r["vehicles"]:
                src += [{"site_id": r["site_id"], "order": 1, "source": "Published trip total",
                         "role": "Sets trips", "value": "28,000 trips a week",
                         "note": "Woolworths Group, 2022. Coles stores are given the same rate",
                         "url": WOW_URL},
                        {"site_id": r["site_id"], "order": 2, "source": "OpenStreetMap",
                         "role": "Sets stores and road distance", "value":
                         f"{r['stores']:,.0f} stores", "note": "20 December 2026", "url":
                         "https://www.openstreetmap.org/copyright"}]
            u = r["dc_source"]
            src.append({"site_id": r["site_id"], "order": 3, "source": "Company or trade source",
                        "role": "Shows the centre exists", "value": r["dc_role"],
                        "note": f"Location is {r['location_basis']} level. "
                        + ("" if u.startswith("http") else u),
                        "url": u if u.startswith("http") else None})
            continue
        if r["rank"] == 6 and not r["electricity_gwh"] and r["covered_t"] is None:
            continue
        r["modelled_types"] = names["D"].get(r["site_id"])
        r["indicative_types"] = names["E"].get(r["site_id"])
        e = pd.concat([ev[ev.facility.eq(r["facility"]) & ~ev.type.str.startswith("underground")],
                       ev_other[ev_other.facility.eq(r["facility"])]])
        loc = folio[folio.group.eq(r["facility"]) & folio.type.eq("locomotives")]
        chk = lit[[r["facility"] in f.split(";") for f in lit.facilities]]
        src += sources(r, pd.concat([e, loc]), chk)
    src = pd.DataFrame(src).replace({np.nan: None})
    src["rank"] = src.groupby("site_id").cumcount() + 1

    allsites = project(allsites)
    # National rail operators have many places, so one point on the map would mislead.
    spread = allsites.facility.isin(SPREAD)
    allsites.loc[spread, ["x", "y"]] = np.nan
    areas = gpd.read_file(root / raw["sa2_boundaries"])[["SA2_CODE21", "geometry"]]
    bm = basemap(areas)
    road = ["cars", "light_commercials", "rigid_trucks", "articulated_trucks", "buses"]
    now = road_fc[road_fc.year.eq(road_fc.year.min())].pivot(
        index="sa2_code", columns="type", values="vehicles")[road].round().reset_index()
    ar = now.merge(sa2[["sa2_code", "sa2_name", "state"]], on="sa2_code") \
        .merge(bm["centres"], on="sa2_code")
    road_total = road_fc.groupby(["type", "year"]).vehicles.sum().reset_index()
    first = road_total[road_total.year.eq(road_total.year.min())].set_index("type").vehicles
    road_total["index"] = road_total.vehicles / road_total.type.map(first)
    road_total["name"] = road_total.type.map(ROAD)

    # Checks
    checks = []

    def check(group, item, model, other, unit, test, source, note):
        checks.append({"group": group, "item": item, "model": model, "comparison": other,
                       "unit": unit, "ratio": model / other, "test": test, "source": source,
                       "note": note})

    new = pd.read_csv(proc / "mines_checks.csv")
    for c in new[~new.note.str.startswith("Already held")].itertuples():
        scale = 100 if c.unit == "share" else 1
        check("Mining companies and fleets", c.item, c.model * scale, c.published * scale,
              "%" if c.unit == "share" else c.unit, c.test, f"{c.source}, {c.period}",
              c.note.removeprefix("New. ").replace("New", ""))

    pt = path_tables(proc, moves, path_cfg, a)
    for c in pd.read_csv(root / paths["evidence"]["paths"]).itertuples():
        check("Paths to 2050", c.item, pt["checks"][c.key], c.published, c.unit, c.test, c.source, c.note)

    ctl = pd.DataFrame(controls["offroad_diesel_ml_fy2024"]).T
    close = pd.read_csv(proc / "offroad_closure_by_state.csv")
    off = float(m.diesel_ml.sum())
    # Road freight operators are left out: their diesel is already in the road vehicle total.
    rail = float(m[m.anzsic.str[:2].eq("47")].road_rail_ml.sum())
    road_ml, rest = float(sa2.road_diesel_kl.sum() / 1000), float(close.remainder_ml.sum())
    national = float(ctl.sum().sum() + controls["transport_diesel_ml_fy2024"])
    check("National diesel", "All diesel", off + rail + road_ml + rest, national, "ML",
          "Partly by design", "Australian Energy Statistics, 2023-24",
          "Off-road diesel away from named sites is a remainder, so it closes by design")
    aes = "Australian Energy Statistics, 2023-24"
    for s in ["WA", "QLD", "NSW", "SA", "NT", "VIC", "TAS"]:
        c = close[close.state.eq(s) & close.sector.eq("mining")].iloc[0]
        check("Mining diesel by state", s, c.named_sites_ml, c.statistics_ml, "ML",
              "Independent", aes, "Model year is 2024-25")
    abs_mining = 449 / a["diesel_gj_per_kl"] * 1000
    check("Mining diesel, other source", "All mining", float(close[close.sector.eq("mining")]
          .named_sites_ml.sum()), abs_mining, "ML", "Independent",
          "ABS Energy Account, 2023-24", "Unresolved. The two official figures differ by about "
          f"{abs_mining - ctl.mining.sum():,.0f} ML")
    for r in lit.itertuples():
        check("Company diesel", r.group, r.modelled_ml, r.published_ml, "ML",
              "Independent" if r.basis == "actual" else "Different basis",
              r.period, r.source)
    pil = fleet[fleet.type.eq("haul_trucks")].merge(m[["site_id", "responsible_emitter"]],
                                                    on="site_id")
    groups = {"BHP Pilbara trucks": (lit[lit.group.eq("BHP Pilbara mines")].facilities.iloc[0],
                                     300, "Company, 2022. Published figure is approximate"),
              "Rio Tinto Pilbara trucks": (lit[lit.group.eq("Rio Tinto Pilbara")]
                                           .facilities.iloc[0], 430,
                                           "Company, 2023. Covers 17 mines, the model 10 sites")}
    for name, (sites, n_pub, note) in groups.items():
        check("Haul trucks", name, float(pil[pil.facility.isin(sites.split(";"))].central.sum()),
              n_pub, "trucks", "Independent", "Company filings", note)
    count = stores.network.value_counts()
    check("Stores", "Woolworths", int(count["Woolworths"]), 1137, "stores", "Independent",
          "ScrapeHero, June 2026", "Store list from OpenStreetMap")
    check("Stores", "Coles", int(count["Coles"]), 874, "stores", "Independent",
          "ScrapeHero, August 2026", "Store list from OpenStreetMap")
    served = cent.set_index("dc_id").stores
    for i, name, pub, test, source, note in [
            ("C01", "Coles Redbank", 219, "Partly by design", "Coles media release, 2023",
             "The published southern limit was an input"),
            ("C02", "Coles Kemps Creek", 229, "Partly by design", "itnews, August 2024",
             "Published figure is at full capacity"),
            ("W03", "Woolworths Moorebank", 266, "Independent", "Minister's speech, 2025",
             "Published figure is a minimum, once fully running")]:
        check("Stores per centre", name, float(served[i]), pub, "stores", test, source, note)
    cen = pd.read_parquet(root / raw["vehicle_census"]).groupby("servo_class").no_vehicles.sum()
    reg = {"Cars": ("cars", ["passenger"]), "Light commercials": ("light_commercials", ["lcv"]),
           "Rigid trucks": ("rigid_trucks", ["light_rigid", "heavy_rigid"]),
           "Articulated trucks": ("articulated_trucks", ["articulated"]),
           "Buses": ("buses", ["light_bus", "heavy_bus"])}
    for name, (col, cls) in reg.items():
        check("Recon against the vehicle census", name, float(sa2[col].sum()), float(cen[cls].sum()), "vehicles",
              "Independent", "Vehicle census, 2026", "The census is now used for counts. Recon "
              "(2025) is used for growth")

    balance = [{"part": p, "ml": v, "basis": b} for p, v, b in [
        ("Road vehicles", road_ml, "Recon, 2025"), ("Named sites, off-road", off,
         "This model, 2024-25"), ("Rail operators", rail,
         "This model, 2024-25"), ("Off-road elsewhere", rest, "Statistics less named sites"),
        ("Not explained", national - off - rail - road_ml - rest, "Gap to the statistics")]]

    # Vehicle types
    types = veh.groupby(["type", "type_name"]).agg(
        low=("low", "sum"), central=("central", "sum"), high=("high", "sum"),
        sites=("site_id", "nunique")).reset_index()
    split = veh.pivot_table(index="type", columns="basis", values="central", aggfunc="sum",
                            fill_value=0)
    for b in ("counted", "modelled", "indicative"):
        types[b] = types.type.map(split[b])
    types["counted_share"] = types.counted / types.central
    types.loc[types.type.eq("delivery_trucks"), ["low", "high"]] = np.nan
    group = {k: g for g, ks in GROUPS.items() for k in ks}
    types["group"] = types.type.map(group)
    order_g = {g: i for i, g in enumerate(GROUPS)}
    types = types.assign(o=types.group.map(order_g)).sort_values(
        ["o", "central"], ascending=[True, False]).drop(columns="o")

    # Sites with a published count, against what diesel alone would have given.
    anchors = {"Tarrawonga Coal Mine", "Newmont Tanami Operation"}
    trial = ev_other.merge(model_only, on=["facility", "type"], suffixes=("", "_m"))
    trial = trial[trial.type.isin(["haul_trucks", "ug_trucks", "ug_loaders", "dozers",
                                   "excavators", "straddle_carriers"])]
    trial = trial.assign(name=trial.type.map(PLANT), published=trial["count"], ratio=trial.central
                         / trial["count"], within=trial["count"].between(trial.low, trial.high),
                         used_to_build=trial.facility.isin(anchors))
    trial["test"] = np.where(trial.used_to_build, "Used to build the rule", np.where(
        trial.basis.eq("at_least"), "Published count is partial and old", "Independent"))
    trial.loc[trial.type.eq("straddle_carriers"), "test"] = "Used to build the rule"
    pooled = trial.type.isin(["dozers", "excavators"]) & trial.test.eq("Independent") \
        & ~trial.facility.eq("Koolan Island Operations")
    trial.loc[pooled, "test"] = "Partly used to build the rule"
    trial = trial[~trial.facility.str.startswith("Patrick")]
    by_state = veh.merge(allsites[["site_id", "state"]], on="site_id").pivot_table(
        index=["type", "type_name"], columns="state", values="central", aggfunc="sum",
        fill_value=0).reset_index()
    by_state = by_state.set_index("type").loc[types.type].reset_index()

    oc = d[d.kind.eq("Open-cut mine") & d.offroad_ml.notna()]
    trucks_n = float(fleet[fleet.type.eq("haul_trucks")].central.sum())
    order = m.diesel_ml[m.diesel_ml > 0].sort_values(ascending=False)
    half = int((order.cumsum() < order.sum() / 2).sum() + 1)
    bigw = links.merge(stores[["site_id", "network"]], on="site_id")
    near = bigw[~bigw.long_haul]
    over = ceil[ceil.over & ceil.independent]
    ftc = a["fuel_tax_credit_per_litre"]
    ocml = float(oc.offroad_ml.sum())
    out = pd.read_csv(root / raw["recon_output"])
    coal = out[out.category.eq("0601 Coal mining")].groupby("year").value.sum()
    facts = {
        "sites": len(allsites), "named_sites": len(m), "vehicles": float(veh.central.sum()),
        "vehicle_sites": veh.site_id.nunique(), "diesel_sites": int(d.diesel_total.gt(0).sum()),
        "haul_trucks": trucks_n, "open_cut_sites": len(oc), "open_cut_ml": ocml,
        "counted_share": float(veh[veh.counted].central.sum() / veh.central.sum()),
        "balance_share": (off + rail + road_ml + rest) / national,
        "half_sites": half, "half_of_sites": len(order), "half_share": half / len(order),
        "ftc_total_bn": ocml * ftc / 1000, "ftc_per_truck_m": ocml * ftc / trucks_n,
        "ml_per_truck": ocml / trucks_n,
        "petrol_kl_per_car": float(sa2.road_petrol_kl.sum() / sa2.cars.sum()),
        "cars_per_truck": round(ocml / trucks_n * 1000 / float(
            sa2.road_petrol_kl.sum() / sa2.cars.sum()), -2),
        "electrify_twh": ocml * gwh / 1000,
        "electrify_low_twh": ocml * gwh / 1000 * k["tank_to_wheel_low"] / k["engine_efficiency"],
        "mine_electricity_twh": float(oc.electricity_gwh.sum() / 1000),
        "electrify_ratio": ocml * gwh / float(oc.electricity_gwh.sum()),
        "ceiling_tested": int(ceil.independent.sum()), "ceiling_over": len(over),
        "mining_gap_ml": abs_mining - float(ctl.mining.sum()),
        "long_haul_store_share": float(bigw[bigw.long_haul].site_id.nunique()
                                       / bigw.site_id.nunique()),
        "long_haul_km_share": float(bigw[bigw.long_haul].truck_km_per_year.sum()
                                    / bigw.truck_km_per_year.sum()),
        "bigw_trip_share": float(near[near.network.eq("BIG W")].trips_per_week.sum()
                                 / near.trips_per_week.sum()),
        "bigw_km_share": float(near[near.network.eq("BIG W")].truck_km_per_year.sum()
                               / near.truck_km_per_year.sum()),
        "home_based_m": float(cover.home_based.sum() / 1e6),
        "businesses_m": float(cover.total.sum() / 1e6),
        "makers_mapped": float(cover[cover.division.eq("C")].found.sum()),
        "makers_with_premises": float(cover[cover.division.eq("C")].with_premises.sum()),
        "makers_share": float(cover[cover.division.eq("C")].found.sum()
                              / cover[cover.division.eq("C")].with_premises.sum()),
        "premises_mapped": float(prem.mapped.sum()),
        "shops_listed": float(prem.set_index("division").listed["G"]),
        "shops_with_premises": float(prem.set_index("division").with_premises["G"]),
        "overture_left_out": float(prem.left_out.sum()),
        "premises_all": len(pd.read_parquet(proc / "business_vehicles_2026.parquet",
                                            columns=["site_id"])),
        "biz_road_m": sum(r["total"] for r in biz["business_where"] if r["type"] in ROAD) / 1e6,
        "vehicles_new": float(other.central.sum()), "sites_new": int(other.site_id.nunique()),
        "engine_sites": int(classes.site_class.eq("none").sum()),
        "engine_ml": float(m[m.site_id.isin(classes[classes.site_class.eq("none")].site_id)]
                           .diesel_ml.sum()),
        "indicative_share": float(veh[veh.basis.eq("indicative")].central.sum()
                                  / veh.central.sum()),
        "census_trucks_m": float(cen[["light_rigid", "heavy_rigid", "articulated"]].sum() / 1e6),
        "trucks_2051_m": float(road_total[road_total.year.eq(2051) & road_total.type.isin(
            ["rigid_trucks", "articulated_trucks"])].vehicles.sum() / 1e6),
        "haul_all": float(veh[veh.type.eq("haul_trucks")].central.sum()),
        "mine_vehicle_share": float(moves[mine].vehicle_share.sum()),
        "mine_fuel_share": float(moves[mine].fuel_share.sum()),
        "light_vehicle_share": float(moves[light].vehicle_share.sum()),
        "light_fuel_share": float(moves[light].fuel_share.sum()),
        "inputs": len(register), "inputs_tank": int(register.kind.str.startswith("Think").sum()),
        "inputs_tank_high": int((register.kind.str.startswith("Think") & register.effect.eq("High")).sum()),
        "inputs_official": int(register.kind.str.startswith("Government").sum()),
        "inputs_judged": int(register.kind.eq("Judgement").sum()), "inputs_confirmed": int(register.status.eq("Confirmed").sum()),
        **mine_facts(fleetwide, allsites), **path_facts(pt), "abs_excess": abs_mining / float(new.published[0]) - 1,
        "coal_2051": float(coal[2051] / coal[2026]),
        "coal_drop_2026": float(1 - coal[2026] / coal[2025]),
        "nox_factor": factor, "ml_rule_low": 0.0, "ml_rule": 0.0, "ml_rule_high": 0.0,
    }
    cal = pd.read_csv(proc / "fleet_calibration.csv")
    facts.update(ml_rule=float(cal.ml.sum() / cal["count"].sum()),
                 ml_rule_low=float(cal.ml_per_truck.min()),
                 ml_rule_high=float(cal.ml_per_truck.max()),
                 loo_low=float(cal.loo_error.min()), loo_high=float(cal.loo_error.max()),
                 n2o_factor=a["emission_factors"][OFFROAD]["n2o"],
                 gj_per_kl=a["diesel_gj_per_kl"], pm_low=a["diesel_pm25_to_nox_band"][0],
                 pm_high=a["diesel_pm25_to_nox_band"][1], gwh_per_ml=gwh,
                 census_trucks_ratio=float(sa2[["rigid_trucks", "articulated_trucks"]].sum()
                                           .sum() / cen[["light_rigid", "heavy_rigid",
                                                         "articulated"]].sum()))
    ceil_out = ceil[ceil.independent & ceil.used.gt(0)].merge(
        m[["site_id", "state"]], on="site_id")[["site_id", "facility", "state", "kiln_sector",
                                                "main_fuel", "covered_t", "onsite_t", "kiln_t",
                                                "used", "over"]].sort_values("used",
                                                                             ascending=False)
    company = [
        ("Australia Post", "All vehicles", 12500), ("Cleanaway", "Specialist vehicles", 6350),
        ("Woolworths Group", "Home delivery vehicles", 1200),
        ("BHP Pilbara", "Support plant, not split by type", 500),
        ("Fortescue", "Excavators", 70),
        ("BHP Pilbara", "Excavators", 45)]
    machines = pd.read_csv(proc / "offroad_machines.csv")
    keep = ["site_id", "facility", "responsible_emitter", "kind", "state", "sa2_name", "x", "y",
            "rank", "rank_name", "vehicles", "low", "high", "counted_vehicles", *PLANT,
            "diesel_total", "diesel_ml", "diesel_ml_low", "diesel_ml_high", "diesel_method", "trips_per_week",
            "median_round_trip_km", "road_ml", "agreement"]
    detail = ["site_id", "mine_type", "method", "confidence", "fit_error", "covered_t", "co2_t",
              "ch4_t", "n2o_t", "offroad_ml", "road_rail_ml", "gas_tj", "fugitive_nox_t",
              "fugitive_pm25_t", "nox_ml", "npi_status", "capped", "kiln_sector", "main_fuel",
              "heat_tj", "kiln_t", "electricity_gwh", "generation_gwh",
              "electricity_confidence", "used", "onsite_t", "electrify_gwh", "stores", "dcs",
              "long_haul", "site_class", "output_2036", "split_year", "road_ml_low", "dc_role", "location_basis"]
    has = allsites[allsites["rank"].le(5) | allsites.covered_t.notna()
                   | allsites.electricity_gwh.notna() | allsites.kind.eq("Distribution centre")]
    long = transition.servo_shares(*(pd.read_parquet(root / raw[k]) for k in ("servo_classes", "servo_years")), path_cfg)
    ends_2050 = [float(q[1, -1]) for q in long["current"].values()]             # central case, rigid and articulated
    facts |= {"s_long_low": min(ends_2050), "s_long_high": max(ends_2050)}
    firms = companies.tables(companies.build(proc, root / paths["evidence"]["plans"], path_cfg, mines_cfg, owners, a,
                                             PLANT), owners["least_ml"])
    still = pd.read_csv(root / paths["evidence"]["fixed_diesel"]).set_index("site_id").share
    cost, cost_facts = macc.tables(root, paths, macc_cfg, a, cal, still, clean)
    return {
        **{k: clean(v) for k, v in firms.items()}, **cost,
        "sites": clean(allsites[keep]), "detail": clean(has[detail]),
        "vehicles": clean(veh[["site_id", "type", "type_name", "low", "central", "high",
                               "level", "basis"]]),
        "sources": clean(src), "types": clean(types), "types_state": clean(by_state),
        "areas": clean(ar), "checks": checks, "balance": balance, "ceiling": clean(ceil_out),
        "facts": [{"key": k, "value": v} for k, v in (facts | cost_facts).items()],
        "company": [{"company": c, "vehicles": v, "count": n} for c, v, n in company],
        "machines": clean(machines[["sector", "machine", "count"]]), "basemap": bm["states"],
        "road": clean(road_total), "premises": clean(prem), **biz,
        "input_register": clean(register), "moves": clean(moves), "archetypes": clean(archetypes),
        **{k: clean(pt[k]) for k in ("paths_groups", "paths_total", "paths_policy", "paths_costs", "paths_tests", "nz_change", "nz_why", "nz_fixes", "nz_steps",
                                     "nz_years", "coal_mines",
                                     "site_paths")},
        "mines_years": clean(fleetwide["years"][["run", "year", "share", "p10", "p90", "swap", "hybrid",
                                                 "mines", "lost_m"]].round(4)),
        "mines_sites": clean(fleetwide["sites"].drop(columns=["group", "life_known", "due_early"]).round(3)),
        "mines_cases": clean(fleetwide["cases"].round(2)),
        "mines_refine": clean(fleetwide["refine"].drop(columns=["diesel"])),
        "trials": clean(trial[["facility", "type", "name", "published", "low", "central", "high",
                               "ratio", "within", "test"]])}


PATH_NAMES = {"large_haul": "Haulage at large mines", "fixed": "Generators, pumps and other fixed use",
              "pit_haul": "Haulage at small mines and quarries"}
ROAD_TRUCKS = ["long_freight", "country_stores", "city_stores", "local_freight", "waste", "farm_trucks",
               "own_goods"]


BANDS = {"near": ", near base", "far": ", beyond 100 km"}
OPTION_NAMES = {"diesel": "Diesel", "battery": "Fixed charging", "swap": "Battery swap",
                "hybrid": "Plug-in hybrid", "hydrogen": "Hydrogen"}
COAL = ["thermal", "metallurgical"]


def path_tables(proc: Path, moves: pd.DataFrame, cfg: dict, reg: dict) -> dict:
    """Tables for the yearly paths, and the model's side of the outside checks."""
    n, r = pd.read_csv(proc / "paths_national.csv"), pd.read_csv(proc / "paths_ranges.csv")
    name = {**moves.set_index("move")["name"], **PATH_NAMES}
    total = r.merge(n.groupby(["run", "year"], as_index=False)[["emissions_kt", "power_gwh"]].sum())
    total = total.drop(columns=["median", "fuel_low", "fuel_high"]).assign(
        **{k: total[c] / 1000 for k, c in (("mt", "emissions_kt"), ("low", "low"), ("high", "high"),
                                           ("twh", "power_gwh"))})[
        ["run", "year", "mt", "low", "high", "twh"]]
    five = ["battery", "swap", "hybrid", "hydrogen"]
    g = n[n.year.isin([2026, 2030, 2035, 2040, 2045, 2050])] \
        .groupby(["run", "move", "year"], as_index=False)[[*five, "work", "emissions_kt"]].sum()
    g["name"], g["mt"] = g.move.map(name), g.emissions_kt / 1000
    for k in five:
        g[k] = (g[k] / g.work.where(g.work > 0)).round(4)
    g = g[["run", "move", "year", "name", *five, "mt"]]
    cost = pd.read_csv(proc / "paths_costs.csv", keep_default_na=False, na_values=[""])
    cost["band"] = cost.band.fillna("")
    cost.insert(1, "name", cost.move.map(name) + cost.band.map(BANDS).fillna(""))
    cost.loc[cost.move.eq("long_freight") & cost.band.eq(""), "name"] = "Road trains on mine haul roads"
    cost["cheapest"] = cost.cheapest_2035.map(OPTION_NAMES)
    s = pd.read_parquet(proc / "paths_sites.parquet")
    wide = [s[s.run.eq(run)].pivot(index="site_id", columns="year", values="emissions_t")
            .rename(columns=lambda y, p=p: f"{p}{y}") for run, p in (
                ("current", "c"), ("all", "a"), ("net_zero", "z"))]
    now = s[s.run.eq("current")]
    gwh = now.pivot(index="site_id", columns="year", values="power_gwh")
    open_ = now.pivot(index="site_id", columns="year", values="open")
    lost = pd.read_csv(proc / "mines_sites.csv").set_index("site_id")[["lost_m", "bear_current", "bear_tax_cap"]]
    site = pd.concat([*wide, gwh[[2040, 2050]].rename(columns=lambda y: f"g{y}"),
                      open_[[2035, 2050]].rename(columns=lambda y: f"o{y}"), lost], axis=1) \
        .reindex(wide[0].index).reset_index()
    q = n[n.run.eq("current")]
    t = q[q.move.isin(ROAD_TRUCKS)].groupby("year")[
        ["electric", *five, "work", "electric_ml", "all_diesel_ml", "emissions_kt"]].sum()
    heavy = q[q.move.isin([*ROAD_TRUCKS, "buses"])].groupby("year")[["hydrogen", "work"]].sum()
    wide_mt = q[q.move.isin([*ROAD_TRUCKS, "buses"])].groupby("year").emissions_kt.sum() / 1000
    pits = q[q.move.isin(["large_haul", "mine_support", "pit_haul", "ug_haul", "ug_crew"])].groupby("year").emissions_kt.sum()
    car = q[q.move.eq("cars")].set_index("year")
    closing = pd.read_csv(proc / "site_closures.csv")
    coal = closing[closing.kind.isin(COAL) & closing["size"].gt(5)].sort_values("size", ascending=False)
    coal = coal[["site_id", "facility", "kind", "known", "mid", "size", "open_2030", "open_2035",
                 "open_2040", "open_2050"]].rename(columns={"size": "diesel_ml", "mid": "last_year"})
    coal["last_year"] = coal.last_year.where(coal.known)
    tests = pd.read_csv(proc / "paths_tests.csv")
    base = q.groupby("year").emissions_kt.sum() / 1000
    k = tests.assign(mt=tests.emissions_kt / 1000).pivot(index=["run", "name"], columns="year", values="mt")
    test = pd.DataFrame({"mt_2035": k[2035], "mt_2050": k[2050], "change_2035": k[2035] - base[2035],
                         "change_2050": k[2050] - base[2050],
                         "change_total": k.sum(axis=1) - base.sum()}).reset_index()
    return {"paths_groups": g, "paths_total": total, "paths_costs": cost, "site_paths": site.round(2),
            "paths_policy": pd.read_csv(proc / "paths_scorecard.csv"), "paths_tests": test,
            "coal_mines": coal, "national": n, "closures": closing,
            "limit": pd.read_csv(proc / "limit_test.csv"), "power": pd.read_csv(proc / "power_test.csv"),
            "trolley": pd.read_csv(proc / "paths_trolley.csv"),
            **net_zero_tables(proc, n, name, cfg, reg),
            "checks": {**{f"trucks_{y}": float(t.electric[y]) for y in (2030, 2040, 2050)},
                       **{f"truck_work_{y}": float(100 * t.electric_ml[y] / t.all_diesel_ml[y]) for y in (
                           2035, 2040, 2050)},
                       "truck_fleet_2050": float(100 * t.electric[2050] / t.work[2050]),
                       "truck_mt_2050": float(t.emissions_kt[2050] / 1000),
                       "truck_bus_mt_2040": float(wide_mt[2040]), "mines_fall_2040": float(100 * (1 - pits[2040] / pits[2026])),
                       **{f"cars_{y}": float(100 * car.electric[y] / car.work[y]) for y in (2030, 2050)},
                       "hydrogen_2050": float(100 * heavy.hydrogen[2050] / heavy.work[2050]),
                       "truck_share_2050": float(t.electric[2050] / t.work[2050]),
                       "truck_hybrid_2050": float(t.hybrid[2050] / t.work[2050])}}


WHY = {"long": "Long trips with no charger on the road", "cost": "Buyers still choose diesel or a hybrid",
       "unsuited": "No battery machine can do the work yet", "site": "The mine has not converted",
       "old": "Older vehicles still in use", "fixed": "Generators and pumps"}


def net_zero_tables(proc: Path, n: pd.DataFrame, name: dict, cfg: dict, reg: dict) -> dict:
    """Why emissions stay high, what each correction did, and the net zero package step by step."""
    tonnes = cfg["tonnes_per_kl"]

    def mt(d, col):
        return float((d[col] * d.move.map(lambda k: tonnes["petrol" if k == "cars" else "diesel"])).sum() / 1000)
    q = n[n.run.eq("current")]
    a, b = q[q.year.eq(2026)], q[q.year.eq(2050)]
    held = pd.read_csv(proc / "paths_held.csv")
    now, end = float(a.emissions_kt.sum() / 1000), float(b.emissions_kt.sum() / 1000)
    clean = sum(mt(a, k) for k in ("electric_ml", "hybrid_ml", "renewable_ml"))      # already cut today
    grow = mt(held[held.year.eq(2050)], "ml") - mt(held[held.year.eq(2026)], "ml")
    moved = mt(b, "all_diesel_ml") - mt(a, "all_diesel_ml") - grow
    change = [("Now, 2026", now, "total"), ("More freight and travel", grow, "change"),
              ("Sites that shut", moved, "change"), ("Battery vehicles", clean - mt(b, "electric_ml"), "change"),
              ("Hybrids and other fuel", -mt(b, "hybrid_ml") - mt(b, "renewable_ml"), "change"),
              ("2050, current settings", end, "total")]
    change = pd.DataFrame(change, columns=["part", "mt", "kind"])
    w = pd.read_csv(proc / "paths_why.csv")
    w["name"] = w.move.map(name)
    w[list(WHY)] /= 1000
    w["mt"] = w[list(WHY)].sum(axis=1)
    fix = pd.read_csv(proc / "paths_fixes.csv")
    f = fix[fix.year.eq(2050)].groupby("run").emissions_kt.sum() / 1000
    labels = {q["key"]: q["name"] for q in cfg["was"]}
    fixes, last = [{"part": "Before", "mt": f["before"], "change": 0.0}], f["before"]
    for k, label in labels.items():
        fixes.append({"part": label, "mt": f[k], "change": f[k] - last})
        last = f[k]
    climb, out = pd.read_csv(proc / "paths_net_zero.csv"), pd.read_csv(proc / "paths_without.csv")
    t = climb.groupby("run").agg(mt=("emissions_kt", "sum"), cost=("cost_m", "sum")) / 1000
    e = climb[climb.year.eq(2050)].groupby("run")[["emissions_kt", "renewable_ml", "power_gwh", "cost_m"]].sum() / 1000
    o = out[out.year.eq(2050)].groupby("run")[["emissions_kt", "renewable_ml"]].sum() / 1000
    total = out.groupby("run").cost_m.sum() / 1000
    rows, prev = [], "current"
    for s in cfg["net_zero"]:
        k = s["key"]
        rows.append({"step": k, "name": s["name"], "why": s["why"], "mt_2050": e.emissions_kt[k],
                     "cut_2050": e.emissions_kt[prev] - e.emissions_kt[k], "cut_total": t.mt[prev] - t.mt[k],
                     "cost_bn": t.cost[k] - t.cost[prev],
                     "fuel_without": o.renewable_ml[k] if k != "clean_fuel" else np.nan,
                     "mt_without": o.emissions_kt[k],
                     "cost_without": total[k] - t.cost["clean_fuel"]})
        prev = k
    y = climb[climb.run.isin(["current", "fixed", "clean_fuel"])].groupby(["run", "year"])[
        ["renewable_ml", "power_gwh", "cost_m", "emissions_kt"]].sum() / 1000
    fuel = pd.DataFrame({"fuel_bl": y.renewable_ml["clean_fuel"], "twh": y.power_gwh["clean_fuel"],
                         "twh_current": y.power_gwh["current"], "cost_bn": y.cost_m["clean_fuel"] - y.cost_m["current"],
                         "cost_before_fuel_bn": y.cost_m["fixed"] - y.cost_m["current"]}).reset_index()
    rem, all_fuel = reg["removals"], sum(r["gl"] for r in clean_price.stack(reg, 2050))
    used = float(fuel.fuel_bl.iloc[-1])
    trace = used * 1000 * tonnes["diesel"] * rem["never_zero"] / 1000
    left = float(e.emissions_kt["fixed"])
    late, last_ = out[out.run.eq("late")], out[out.run.eq("fuel_late")]
    span = pd.read_csv(proc / "paths_ranges.csv").query("run == 'net_zero' and year == 2050").iloc[0]
    facts = {"z_fuel_lo": float(span.fuel_low / 1000), "z_fuel_hi": float(span.fuel_high / 1000),
             "z_held_cost": float(last_.cost_m.sum() / 1000 - t.cost["fixed"]),
             "z_held_mt": float(last_.emissions_kt.sum() / 1000 - t.mt["clean_fuel"]),
             "z_left": left, "z_end": float(e.emissions_kt["clean_fuel"]), "z_trace": trace,
             "z_fuel": used, "z_supply": all_fuel, "z_supply_share": used / all_fuel,
             "z_ours": all_fuel - clean_price.outside(reg, 2050), "z_twh": float(fuel.twh.iloc[-1]),
             "z_twh_current": float(fuel.twh_current.iloc[-1]),
             "z_saving_bn": float(-(t.cost["fixed"] - t.cost["current"])),
             "z_fuel_cost_bn": float(t.cost["clean_fuel"] - t.cost["fixed"]),
             "z_cost_bn": float(t.cost["clean_fuel"] - t.cost["current"]),
             "z_cost_2050": float(fuel.cost_bn.iloc[-1]),
             "z_save_2050": float(-fuel.cost_before_fuel_bn.iloc[-1]),
             "z_fuel_2050": float(fuel.cost_bn.iloc[-1] - fuel.cost_before_fuel_bn.iloc[-1]),
             "z_removals_bn": left * rem["price"] / 1000, "z_cut_total": float(t.mt["current"] - t.mt["clean_fuel"]),
             "z_cut_before": float(t.mt["current"] - t.mt["fixed"]),
             "z_late_mt": float(late[late.year.eq(2050)].emissions_kt.sum() / 1000),
             "z_late_total": float(late.emissions_kt.sum() / 1000 - t.mt["clean_fuel"]),
             "z_per_t": float((t.cost["clean_fuel"] - t.cost["fixed"]) * 1000 / (t.mt["fixed"] - t.mt["clean_fuel"])),
             "z_before": float(f["before"]), "z_grow": grow, "z_shut": -moved,
             "z_battery": mt(b, "electric_ml") - clean, **{f"z_why_{k}": float(w[k].sum()) for k in WHY},
             **{f"z_mt_{y_}": float(y.emissions_kt["clean_fuel", y_]) for y_ in (2030, 2035, 2040, 2045)}}
    return {"nz_change": change, "nz_why": w[["move", "name", "mt", *WHY]].sort_values("mt", ascending=False),
            "nz_fixes": pd.DataFrame(fixes), "nz_steps": pd.DataFrame(rows), "nz_years": fuel, "nz_facts": facts}


def path_facts(pt: dict) -> dict[str, float]:
    """Single figures for the page from the yearly paths."""
    t, n = pt["paths_total"].set_index(["run", "year"]), pt["national"]
    p, line = pt["paths_policy"].set_index("run"), pt["trolley"]
    mines = ["large_haul", "mine_support", "pit_haul", "ug_haul", "ug_crew"]
    on = n[n.run.eq("current")]
    by = {y: on[on.year.eq(y)].groupby("move").emissions_kt.sum() for y in (2026, 2050)}
    part = {k: {y: float(b.reindex(m).sum() / b.sum()) for y, b in by.items()}
            for k, m in (("mines", mines), ("trucks", ROAD_TRUCKS))}
    w = pt["power"]
    w = w[w.scenario.eq("current") & w.today_gwh.gt(0) & w.charging_gwh.gt(1)].set_index("calendar_year")
    lim = pt["limit"]
    lim = lim[lim.fair & lim.limit_t.gt(0)].groupby("calendar_year").over.agg(["sum", "size"])
    tr = line[line.worth_now_m.gt(0)]
    x, c = pt["paths_tests"].set_index("run"), pt["closures"]
    coal = c[c.kind.isin(COAL) & c["size"].gt(0.5)]
    thermal = coal[coal.kind.eq("thermal")]
    haul = on[on.move.eq("large_haul")].set_index("year")
    out = {f"p_{r}_{y}": float(t.mt[r, y]) for r in p.index for y in (2026, 2030, 2035, 2040, 2050)}
    out |= {f"x_{r}_{k}": float(x[k][r]) for r in x.index for k in ("change_2035", "change_2050",
                                                                    "change_total")}
    out |= {f"x_{r}_less_2050": -out[f"x_{r}_change_2050"] for r in ("chargers", "dear_diesel")}
    out |= {f"p_{k}_{r}": float(p[c_][r]) for r in p.index if r != "current" for k, c_ in (
        ("public", "public_bn"), ("fuel", "fuel_bn"), ("cut", "cut_mt"))}
    return out | pt["nz_facts"] | {
        "p_truck_work_2050": pt["checks"]["truck_work_2050"] / 100,
        "p_truck_work_2040": pt["checks"]["truck_work_2040"] / 100,
        "p_low_2050": float(t.low["current", 2050]), "p_high_2050": float(t.high["current", 2050]),
        "p_fall_current": 1 - float(t.mt["current", 2050] / t.mt["current", 2026]),
        "p_fall_all": 1 - float(t.mt["all", 2050] / t.mt["all", 2026]),
        "p_twh_2050": float(t.twh["current", 2050]), "p_twh_2040": float(t.twh["current", 2040]),
        "p_mines_2026": part["mines"][2026], "p_mines_2050": part["mines"][2050],
        "p_trucks_2026": part["trucks"][2026], "p_trucks_2050": part["trucks"][2050],
        "p_mines_fall": 1 - float(by[2050].reindex(mines).sum() / by[2026].reindex(mines).sum()),
        "p_farm_2050": float(by[2050].reindex(["farm_machines", "farm_trucks"]).sum() / 1000),
        "p_voucher_t": float(p.public_per_t["voucher"]), "p_fuel_t": float(p.fuel_per_t["clean_fuel"]),
        "p_network_t": float(p.public_per_t["network"]), "p_cap_bn": float(-p.public_bn["tax_cap"]),
        "p_hydrogen_2050": pt["checks"]["hydrogen_2050"] / 100,
        "p_trucks_e_2050": pt["checks"]["trucks_2050"], "p_truck_share_2050": pt["checks"]["truck_share_2050"],
        "p_truck_hybrid_2050": pt["checks"]["truck_hybrid_2050"],
        "p_trolley_now": float(tr.worth_now_m.median()), "p_trolley_cap": float(tr.worth_capped_m.median()),
        "p_sites": len(pt["site_paths"]), "p_lost_bn": float(on.lost_m.sum() / 1000),
        **{f"p_power_{y}": int(w.times[y].gt(1).sum()) for y in (2030, 2040, 2050)},
        **{f"p_power_known_{y}": len(w.loc[[y]]) for y in (2030, 2040, 2050)},
        **{f"p_limit_{y}": int(lim["sum"][y]) for y in (2026, 2050)}, "p_limit_sites": int(lim["size"][2026]),
        "p_hybrid_2035": float(haul.hybrid[2035] / haul.work[2035]),
        "p_hybrid_2050": float(haul.hybrid[2050] / haul.work[2050]),
        "p_swap_2050": float(haul.swap[2050] / haul.work[2050]),
        "c_coal_gone_2040": 1 - float((coal["size"] * coal.open_2040).sum() / coal["size"].sum()),
        "c_mines": len(coal), "c_known": int(coal.known.sum()),
        **{f"c_{k}_{y}": float((q["size"] * q[f"open_{y}"]).sum() / q["size"].sum()) for k, q in (
            ("coal", coal), ("thermal", thermal)) for y in (2035, 2040, 2050)}}


def mine_facts(t: dict[str, pd.DataFrame], sites: pd.DataFrame) -> dict[str, float]:
    """Single figures for the page from the run over every large mine."""
    y, s = t["years"].set_index(["run", "year"]), t["sites"]
    n, g, r = s.trucks.sum(), t["groups"], t["refine"].set_index("input")
    over = g[g.over_cap]
    kiln = sites.set_index("site_id").electricity_gwh.reindex(s.site_id)
    w = t["narrowed"]
    out = {f"m_{run}_{yr}{tag}": float(y.loc[(run, yr), col])
           for run in ("current", "tax_cap", "carbon", "fast", "fast_cap", "no_plan", "short", "short_cap", "long", "long_cap",
                       "no_hybrid")
           for yr in (2030, 2035, 2040, 2045, 2050) for tag, col in (("", "share"), ("_lo", "p10"), ("_hi", "p90"))}
    return out | {
        "m_hybrid_2040": float(y.hybrid["current", 2040]), "m_swap_2040": float(y.swap["current", 2040]),
        "m_hybrid_2050": float(y.hybrid["current", 2050]), "m_swap_2050": float(y.swap["current", 2050]),
        **{f"m_lost_{k}": float(s.lost_m[s.mineral.eq(k)].median()) for k in ("iron", "coal")},
        "m_bear_iron": float(s.bear_tax_cap[s.mineral.eq("iron")].median()),
        "m_best_iron": float(s.bear_tax_cap[s.mineral.eq("iron")].max()),
        "m_top_coal": float(s.bear_tax_cap[s.mineral.eq("coal")].quantile(0.75)),
        **{f"m_can_{n}_{r}": int(s[f"bear_{r}"].ge(d).sum()) for r in ("current", "tax_cap")
           for n, d in (("any", 0.05), ("full", t["cases"].days.iloc[0]))},
        "m_days": float(t["cases"].days.iloc[0]),
        **{f"m_mean_{r}_2050": float(y["mean"][r, 2050]) for r in ("current", "tax_cap")},
        **{f"m_sites_{r}": float(y.mines[r, 2050]) for r in ("current", "tax_cap")},
        "m_dated": int(t["sites"].life_known.sum()), "m_mines": len(s), "m_trucks": float(n), "m_haul_ml": float(s.haul_ml.sum()),
        "m_over_trucks": float(s.trucks[s.over_cap].sum() / n),
        "m_groups_over": len(over), "m_groups_over_ml": float(over.ml.sum() / g.ml.sum()),
        "m_cap_saving_bn": float((over.credits_m - 35).sum() / 1000),
        "m_power_2050_twh": float(y.power_gwh["current", 2050] / 1000),
        "m_power_2050_cap_twh": float(y.power_gwh["tax_cap", 2050] / 1000),
        "m_power_now_twh": float(kiln.sum() / 1000),
        "m_site_facts": float(r.site["Mine life"]),
        "m_width": float(w.width.iloc[0]), "m_width_known": float(w.width.iloc[-1]),
        "m_site_width": float(w.site_width.iloc[0]),
        "m_site_width_known": float(w.site_width.iloc[-1]),
        "m_diesel_current": float(y.diesel_ml["current"].sum()),
        "m_diesel_cap_cut": float(y.diesel_ml["current"].sum() - y.diesel_ml["tax_cap"].sum()),
        "m_diesel_fast_cap_cut": float(y.diesel_ml["current"].sum()
                                       - y.diesel_ml["fast_cap"].sum())}


INDUSTRIES = {
    "A": "Farming, forestry and fishing", "B": "Mining", "C": "Manufacturing",
    "D": "Electricity, gas, water and waste", "E": "Construction", "F": "Wholesale",
    "G": "Retail", "H": "Accommodation and food", "I": "Transport, postal and warehousing",
    "J": "Media and telecommunications", "K": "Finance and insurance", "L": "Rental and property",
    "M": "Professional and technical", "N": "Administrative and support",
    "O": "Public administration", "P": "Education", "Q": "Health and social care",
    "R": "Arts and recreation", "S": "Other services, including repairs"}


BUSINESS = {
    "light_commercials": "Utes and vans", "rigid_trucks": "Rigid trucks",
    "articulated_trucks": "Articulated trucks", "buses": "Buses", "cars": "Cars",
    "forklifts": "Forklifts", "tractors": "Tractors and harvesters",
    "construction_machines": "Construction machines"}
DRAWN = 20  # premises with fewer vehicles are left off the map to keep it quick


def business_tables(proc: Path, fleet: dict) -> dict[str, list]:
    """Vehicles run by businesses: by industry, by where they are, the checks, and larger sites."""
    types = list(BUSINESS)
    k = pd.read_csv(proc / "business_vehicles_by_kind_2026.csv")
    ind = k.groupby(["division", "type"]).vehicles.sum().unstack(fill_value=0)[types] \
        .round().reset_index()
    ind.insert(1, "name", ind.division.map(INDUSTRIES))
    where = pd.read_csv(proc / "business_vehicles_where_2026.csv").set_index("type").loc[types]
    where["total"] = where.sum(axis=1)
    where["name"] = where.index.map(BUSINESS)
    for end in ("low", "high"):
        where[end] = [where.total[t] * fleet["controls"][t][end]
                      / fleet["controls"][t].get("share", fleet["controls"][t].get("total"))
                      for t in types]
    # Counts from registrations have only a small margin, so no range is shown.
    where.loc[["rigid_trucks", "articulated_trucks"], ["low", "high"]] = np.nan
    s = pd.read_parquet(proc / "business_vehicles_2026.parquet")
    s["total"] = s[types].sum(axis=1)
    s = project(s[s.total.ge(DRAWN)])
    s["state"] = locate.state_of(s.sa2_code)
    s["kind"] = s.division.map(INDUSTRIES)
    # Practitioners often trade under their own name, so those two industries are not named.
    s["name"] = s.name.where(~s.division.isin(["M", "Q"])).fillna("Unnamed premises")
    s[[*types, "total"]] = s[[*types, "total"]].astype(float).round(1)
    return {
        "business_industry": clean(ind), "business_where": clean(where.round().reset_index()),
        "business_checks": clean(pd.read_csv(proc / "business_vehicles_checks_2026.csv")),
        "premises_fleet": clean(s[["name", "kind", "state", "x", "y", "total", *types]])}


def by_industry(cover: pd.DataFrame, mapped: pd.DataFrame, left_out: Path) -> pd.DataFrame:
    """Mapped premises against the ABS count of businesses with premises."""
    c = cover.rename(columns={"found": "mapped"})
    c["placed"] = c[[x for x in c if x.startswith("to_place_")]].sum(axis=1)
    out = c.groupby("division")[["with_premises", "mapped", "branches", "placed"]].sum()
    mapped = mapped[mapped.sa2_code.notna()]
    firm = mapped.confidence.ge(0.9) | mapped.source.eq("OpenStreetMap") | mapped.brand.notna()
    out["firm"] = firm.groupby(mapped.division).sum()
    out["left_out"] = (pd.read_csv(left_out).groupby("division").places.sum()
                       if left_out.exists() else 0)
    out = out.fillna(0).loc[list(INDUSTRIES)].reset_index()
    out["listed"] = out.mapped + out.left_out
    out.insert(1, "name", out.division.map(INDUSTRIES))
    return out


BIG = {"coal_mines", "sites", "detail", "sources", "vehicles", "areas", "premises_fleet",
       "mines_years", "mines_sites", "mines_cases",
       "paths_groups", "site_paths", "co_assets", "co_machines", "macc_curve", "macc_curve_owner", "macc_curve_low",
       "macc_curve_owner_low", "macc_ways", "macc_parity", "macc_sites", "macc_options", "site_facts"}  # stored by column order to stay small


def plain(v):
    return v.item() if isinstance(v, np.generic) else v


def write(tables: dict, folder: Path, code: str) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    meta = [{"label": "outputs/dashboard.py", "value": code, "type": "code", "lang": "python"}]
    for name, rows in tables.items():
        if name in BIG:
            cols = list(rows[0])
            body = {"columns": cols, "cells": [[r[c] for c in cols] for r in rows]}
        else:
            body = {"rows": rows}
        if name in ("facts", "checks", "types"):
            body["meta"] = meta
        (folder / f"{name}.json").write_text(json.dumps(
            body, separators=(",", ":"), allow_nan=False, default=plain, ensure_ascii=False),
            encoding="utf-8")
