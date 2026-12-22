import numpy as np
import pandas as pd
import pytest

from onsite.decision import engine, options
from onsite.pipeline import config
from onsite.policy import transition as tr
from onsite.reconcile import ledger

REG = {i["name"]: i for i in config("assumptions")}
CFG, POL = config("transition"), config("policy")
MOVES = list(REG["vehicle_costs"]["value"])


def groups(moves=MOVES, **change):
    return pd.DataFrame({"move": moves, "over_cap": False, "safeguard": False, "ml": 10.0,
                         "vehicles": 100.0, "kl_each": 100.0, "named": True} | change)


def sim(run="current", g=None, size=None):
    g = groups() if g is None else g
    size = np.ones((len(g), 25)) if size is None else size
    return tr.simulate(g, size, REG, CFG["runs"][run], POL, CFG)


def test_every_move_has_costs_and_every_growth_name_exists():
    named = set(config("archetypes")["moves"])
    assert set(MOVES) == named
    assert set(CFG["growth"]) | set(CFG["petrol"]) | set(CFG["road_trucks"]) <= named
    assert set(REG["hydrogen"]["value"]["moves"]) <= named
    assert {m for d in tr.FOLLOWS.values() for m in d.values()} <= named


def test_s_curve_matches_the_haul_truck_engine():
    for y in (-1, 0, 3, 5, 12):
        assert options.s_curve(np.array(float(y)), 10) == pytest.approx(engine.limit(y, 10))


def test_stock_adds_up_every_year():
    size = np.linspace(1, 1.5, 25)[None].repeat(len(MOVES), 0)
    o = sim(size=size)
    total = o["diesel"] + o["battery"] + o["hydrogen"]
    assert total[0] == pytest.approx(size)
    assert min(o[k].min() for k in ("diesel", "battery", "hydrogen")) > -1e-9


def test_first_year_burns_todays_fuel():
    o = sim()
    assert (o["fossil_ml"] + o["renewable_ml"])[0, :, 0] == pytest.approx(10.0)


def test_diesel_cost_by_hand():
    g = groups(["local_freight"], kl_each=6.5)
    v = REG["vehicle_costs"]["value"]["local_freight"]
    rate = REG["hurdle_rate"]["value"]["transport"]["central"]
    own = v["price"] * rate / (1 - (1 + rate) ** -v["pay"])
    hand = own + 6.5 * (1.85 - 0.213) + v["price"] * v["upkeep"]
    assert sim(g=g)["cost"]["diesel"][0, 0, 0] == pytest.approx(hand)


def test_policies_reach_only_who_they_should():
    g = groups(["mine_support", "mine_support", "local_freight"], over_cap=[True, False, False],
               safeguard=[True, True, False])
    a = {r: sim(r, g)["battery"][0, :, -1] for r in CFG["runs"]}
    assert a["tax_cap"][0] > a["current"][0]
    assert a["tax_cap"][1:] == pytest.approx(a["current"][1:])
    assert (a["carbon"][:2] > a["current"][:2]).all() and a["carbon"][2] == pytest.approx(a["current"][2])
    assert a["voucher"][2] > a["current"][2] and a["voucher"][:2] == pytest.approx(a["current"][:2])


def test_mandate_sets_a_floor_and_skips_petrol():
    o = sim("clean_fuel", groups(["trains", "cars"]))
    share = o["renewable_ml"] / (o["renewable_ml"] + o["fossil_ml"])
    assert share[0, 0, 2040 - 2026] == pytest.approx(0.10)
    assert share[0, 1].max() == 0


def test_bus_purchase_rule_is_met():
    assert sim(g=groups(["buses"]))["sales"]["battery"][0, 0, 0] >= 0.45 - 1e-9


def test_vouchers_are_paid_only_for_road_trucks():
    o = sim("voucher", groups(["trains", "own_goods"]))
    assert o["voucher_m"][0, 0].sum() == 0 and o["voucher_m"][0, 1].sum() > 0


def test_site_fuel_is_split_without_loss():
    master = pd.DataFrame({
        "site_id": list("abcd"), "mine_type": ["open_cut", None, None, None], "diesel_ml": [100, 40, 7, 0.0],
        "road_rail_ml": [0, 0, 0, 90.0], "anzsic": ["60", "080", "211", "471"], "source_list": "Safeguard",
        "responsible_emitter": ["BHP IRON ORE", "Small", "Small", "Rail Co"]})
    classes = pd.DataFrame({"site_id": ["b"], "site_class": ["underground"]})
    s = tr.site_groups(master, classes, set(), config("archetypes"), config("mines"), {"BHP"})
    assert s.groupby("site_id").ml.sum().to_dict() == pytest.approx({"a": 100, "b": 40, "c": 7, "d": 90})
    assert set(s[s.site_id.eq("a")].move) == {"large_haul", "mine_support"}
    assert s.set_index("site_id").over_cap["a"].all() and not s.set_index("site_id").over_cap["b"].any()
    assert s.set_index("site_id").move["c"] == "fixed" and s.set_index("site_id").move["d"] == "trains"


def test_ledger_rows_and_limit():
    p = pd.DataFrame({"site_id": ["a"], "year": [2030], "run": ["current"], "move": ["trains"],
                      "fossil_ml": [1.0], "renewable_ml": [0.0], "power_gwh": [35.04],
                      "hydrogen_kt": [0.0], "emissions_t": [2710.0], "low_t": [2000.0],
                      "high_t": [3000.0]})
    m = pd.DataFrame({"site_id": ["a"], "npi_facility_ids": ["1"], "sa2_code": [101]})
    t = ledger.rows(p, m, 0.4)
    assert list(t.columns) == ledger.FIELDS and len(t) == 2
    e = t[t.energy_carrier.eq("electricity")].iloc[0]
    assert e.energy_tj == pytest.approx(35.04 * 3.6) and e.peak_mw == pytest.approx(10.0)
    low = pd.DataFrame({"site_id": ["a"], "calendar_year": [2030], "limit_t": [2000.0]})
    assert len(ledger.problems(t, low)) == 1
    assert ledger.problems(t, low.assign(limit_t=2710.0)).empty
