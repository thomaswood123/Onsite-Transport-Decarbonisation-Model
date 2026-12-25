import numpy as np
import pandas as pd
import pytest

from onsite.decision import options
from onsite.pipeline import config
from onsite.policy import fuel, settings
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


def simulate_with(run, g):
    return tr.simulate(g, np.ones((len(g), 25)), REG, run, POL, CFG)


def test_every_move_has_costs_and_every_growth_name_exists():
    named = set(config("archetypes")["moves"])
    assert set(MOVES) == named
    assert set(CFG["growth"]) | set(CFG["petrol"]) | set(CFG["road_trucks"]) <= named
    assert set(REG["hydrogen"]["value"]["moves"]) <= named
    assert {m for d in tr.FOLLOWS.values() for m in d.values()} <= named


def test_s_curve_by_hand():
    hand = {-1: 0, 0: 0.018, 3: 0.168, 5: 0.5, 12: 0.996}
    for y, share in hand.items():
        assert options.s_curve(np.array(float(y)), 10) == pytest.approx(share, abs=0.001)


def test_support_machines_need_a_converted_site():
    g = groups(["mine_support"], big=True, kind="mine")
    size = np.ones((1, 25))
    a, half, b = (tr.simulate(g, size, REG, CFG["runs"]["tax_cap"], POL, CFG, ready={0: np.full((1, 25), v)})
                  for v in (0.0, 0.5, 1.0))
    assert a["electric"][0, 0].max() == 0 and a["hybrid"][0, 0, -1] > 0
    assert half["electric"][0, 0] == pytest.approx(b["electric"][0, 0] / 2)
    assert (half["diesel"] + sum(half[k] for k in tr.OPTIONS))[0, 0] == pytest.approx(1)


def test_small_mines_plug_in_support_machines_only_as_haulage_converts():
    g = groups(["pit_haul", "mine_support"], big=False, kind="mine", over_cap=True, safeguard=True)
    o = tr.simulate(g, np.ones((2, 25)), REG, CFG["runs"]["tax_cap"], POL, CFG)
    alone = tr.simulate(g[1:].reset_index(drop=True), np.ones((1, 25)), REG, CFG["runs"]["tax_cap"], POL, CFG)
    assert 0 < o["electric"][0, 1, -1] < alone["electric"][0, 0, -1]


def test_large_mine_support_adds_up_to_its_group():
    m = pd.DataFrame({"site_id": ["a", "b"], "over_cap": True})
    s = pd.DataFrame({"site_id": ["a", "b"], "move": "mine_support", "ml": [6.0, 4.0], "over_cap": True,
                      "safeguard": True, "kind": "coal", "big": True})
    g = groups(["mine_support"], big=True, kind="coal", over_cap=True, safeguard=True)
    ready = np.zeros((1, 2, 25))
    ready[0, 0, 5:] = 1
    ramp = np.zeros((1, 2, 25))
    ramp[0, 0, 5:] = np.minimum(1, (np.arange(20) + 1) / 12)
    h = {"work": np.ones((1, 2, 25)), "ready": ready, "ramp": ramp, "new_electric": np.zeros((1, 2, 25))}
    size, run = np.ones((1, 25)), CFG["runs"]["tax_cap"]
    c = tr.converted(h, m, s, g, True)
    assert c[0]["ready"][0, 10] == pytest.approx(0.6)
    o = tr.simulate(g, size, REG, run, POL, CFG, ready={0: c[0]["ready"]})
    never = tr.simulate(g, size, REG, run, POL, CFG, ready={0: np.zeros((1, 25))})
    got = tr.big_support(s, m, g, size, o, never, c, h, True)
    for k in ("fossil_ml", "power_gwh"):
        assert got[k].sum(1)[0] == pytest.approx(o[k][0, 0])
    assert got["fossil_ml"][0, 0, -1] / 6 < got["fossil_ml"][0, 1, -1] / 4


def test_stock_adds_up_every_year():
    size = np.linspace(1, 1.5, 25)[None].repeat(len(MOVES), 0)
    o = sim(size=size)
    total = o["diesel"] + sum(o[k] for k in tr.OPTIONS)
    assert total[0] == pytest.approx(size)
    assert min(o[k].min() for k in ("diesel", *tr.OPTIONS)) > -1e-9


def test_shrinking_work_leaves_no_spare_vehicles():
    size = np.linspace(1, 0.1, 25)[None].repeat(len(MOVES), 0)
    o = sim(size=size)
    assert (o["diesel"] + sum(o[k] for k in tr.OPTIONS))[0] == pytest.approx(size)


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
    g = groups(["pit_haul", "pit_haul", "local_freight"], over_cap=[True, False, False],
               safeguard=[True, True, False])
    a = {r: sim(r, g)["electric"][0, :, -1] for r in CFG["runs"]}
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
    ends = pd.DataFrame({"site_id": ["a", "b"], "kind": ["thermal", "gold"]})
    s = tr.site_groups(master, classes, set(), config("archetypes"), config("mines"), {"BHP"}, ends)
    assert s.groupby("site_id").kind.first().to_dict() == {"a": "coal", "b": "mine", "c": "", "d": ""}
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


def one(v):
    return np.full((1, 1, 1), float(v))


def test_a_copy_of_an_option_wins_no_extra_buyers():
    ones, cost = one(1), {"diesel": one(100), "battery": one(98)}
    alone = options.split(cost, {"battery": ones}, {"battery": ones}, 0.08)
    both = options.split(cost | {"swap": one(98)}, {"battery": ones, "swap": ones},
                         {"battery": ones, "swap": ones}, 0.08)
    assert (both["battery"] + both["swap"]).item() == pytest.approx(alone["battery"].item())
    assert both["swap"].item() == pytest.approx(both["battery"].item())


def test_buyers_held_back_by_supply_take_the_next_best():
    ones, cost = one(1), {"diesel": one(100), "battery": one(80), "hybrid": one(95), "swap": one(1e9)}
    suits = {"battery": ones, "hybrid": ones, "swap": one(0)}
    free = options.split(cost, suits, {"battery": ones, "hybrid": ones, "swap": ones}, 0.08)
    held = options.split(cost, suits, {"battery": one(0.1), "hybrid": ones, "swap": ones}, 0.08)
    assert held["battery"].item() == pytest.approx(0.1)
    assert held["hybrid"].item() > free["hybrid"].item()
    assert sum(v.item() for v in held.values()) == pytest.approx(1)


def test_no_option_does_work_it_does_not_suit():
    ones, cost = one(1), {"diesel": one(100), "battery": one(50), "swap": one(50), "hybrid": one(60)}
    s = options.split(cost, {"battery": one(0.3), "swap": one(0.5), "hybrid": one(0.9)},
                      dict.fromkeys(("battery", "swap", "hybrid"), ones), 0.08)
    assert s["battery"].item() < 0.3 and (s["battery"] + s["swap"]).item() <= 0.5
    assert s["diesel"].item() == pytest.approx(0.1, abs=0.02)


def test_distance_split_keeps_trucks_and_fuel():
    g = groups(["local_freight", "long_freight", "trains"], named=False, kind="", big=False, band="", use=1.0)
    d = tr.by_distance(g, REG)
    assert d.groupby("move").ml.sum().to_dict() == pytest.approx(dict.fromkeys(g.move, 10.0))
    assert d.groupby("move").vehicles.sum().to_dict() == pytest.approx(dict.fromkeys(g.move, 100.0))
    each = d.ml * 1000 / d.vehicles
    assert (each / d.kl_each).round(6).nunique() == 1
    near = d[d.move.eq("local_freight") & d.band.eq("near")].ml.sum() / 10
    assert near == pytest.approx(REG["truck_distance"]["value"]["near"]["rigid"])


def test_long_trips_take_their_electric_share_from_servo():
    g = tr.by_distance(groups(["long_freight"], named=False, kind="", big=False, band="", use=1.0), REG)
    e = np.linspace(0, 0.2, 25)
    servo = {"current": {"articulated": np.array([0 * e, e, 2 * e])}}
    o = tr.simulate(g, np.ones((len(g), 25)), REG, CFG["runs"]["current"], POL, CFG, servo=servo)
    far = g.band.eq("far").to_numpy()
    assert o["electric"][0, far] == pytest.approx(np.tile(e, (far.sum(), 1)))
    assert (o["diesel"] + sum(o[k] for k in tr.OPTIONS))[0] == pytest.approx(1)


def test_lost_output_slows_the_switch_and_counts_revenue():
    g = groups(["ug_haul"])
    size = np.ones((1, 25))
    a, b = (tr.simulate(g, size, REG, r, POL, CFG) for r in ({}, {"lost": "none"}))
    assert a["electric"][0, 0, -1] < b["electric"][0, 0, -1]
    assert a["lost_m"].sum() > 0 and b["lost_m"].sum() == 0


def test_renewable_diesel_follows_the_yearly_price():
    z = tr.costs(groups(["trains"]), REG, {}, POL, CFG)[1]
    want = fuel.from_register(REG, np.arange(2026, 2051)) - REG["diesel_price"]["value"]["central"]
    assert z["dearer"][0, 0] == pytest.approx(want)
    assert want[0] == pytest.approx(3.50 - 1.85, abs=0.02) and want[-1] > want[0] + 1


def test_kiln_rows_fall_as_a_site_shuts():
    m = pd.DataFrame({"site_id": ["a"], "npi_facility_ids": ["1"], "sa2_code": [101]})
    k = pd.DataFrame({"site_id": ["a"], "main_fuel": ["coal"], "heat_tj": [80.0], "kiln_t": [9000.0],
                      "electricity_gwh": [10.0]})
    open_ = pd.DataFrame([[1.0, 0.5]], index=["a"])
    t = ledger.kiln_rows(k, m, open_, {"heat_efficiency": 0.8}, 0.4, [2026, 2027], 2026)
    h = t[t.activity.eq("process_heat")].set_index("calendar_year")
    assert h.energy_tj.to_dict() == pytest.approx({2026: 100.0, 2027: 50.0})
    assert list(t.columns) == ledger.FIELDS


def test_every_purchase_adds_up_when_a_rule_sets_a_floor():
    s = {"diesel": np.array([[[0.6]]]), "hybrid": np.array([[[0.2]]]), "battery": np.array([[[0.1]]]),
         "swap": np.array([[[0.1]]]), "hydrogen": np.array([[[0.0]]])}
    out = options.at_least(s, 0.6)
    assert sum(out.values())[0, 0, 0] == pytest.approx(1)
    assert out["battery"][0, 0, 0] == pytest.approx(0.5)                 # 0.4 more, taken from the rest
    assert out["diesel"][0, 0, 0] == pytest.approx(0.3) and out["hybrid"][0, 0, 0] == pytest.approx(0.1)
    assert options.at_least(s, 0.1)["battery"][0, 0, 0] == pytest.approx(0.1)


def test_old_trucks_match_austroads():
    """Oldest half of trucks, about 11.5% of distance. Over 21 years old, about 4%. Average age, 14.8."""
    d = REG["truck_distance"]["value"]
    light, middle, hard = d["use_sold_on"]                       # a third of trucks each
    y0, y1, y2 = d["years_sold_on"]
    assert (light + middle / 2) / 3 == pytest.approx(0.115, abs=0.02)
    assert light / 3 * (y0 + y1 + y2 - 21) / y0 == pytest.approx(0.04, abs=0.01)
    assert (y2 / 2 + (y2 + y1 / 2) + (y2 + y1 + y0 / 2)) / 3 == pytest.approx(14.8, abs=0.5)
    assert light + middle + hard == pytest.approx(3)


def test_steps_build_on_each_other_and_can_run_late():
    steps = [{"key": "a", "name": "A", "why": "", "standards": {"cars": {2030: 0.5}}},
             {"key": "b", "name": "B", "why": "", "standards": {"utes": {2031: 1.0}}, "works_paid": 0.3}]
    last = settings.ladder(steps)["b"]
    assert set(last["standards"]) == {"cars", "utes"} and last["works_paid"] == 0.3
    assert settings.later(last, 5)["standards"]["utes"] == {2036: 1.0}
    assert last["standards"]["utes"] == {2031: 1.0}


def test_credit_ends_except_on_farms():
    run, years = {"credit_end": {"from": 2028, "to": 2030, "except": ["farm_machines"]}}, np.arange(2026, 2032)
    assert settings.credit_kept(run, years).tolist() == pytest.approx([1, 1, 2 / 3, 1 / 3, 0, 0])
    assert settings.credit_kept(run, years, "farm_machines").min() == 1


def test_package_leaves_no_diesel_burnt():
    last = list(settings.ladder(CFG["net_zero"]).values())[-1]
    o = simulate_with(last, groups(["trains", "own_goods", "farm_machines"]))
    assert o["fossil_ml"][0, :, -1] == pytest.approx(0, abs=1e-9)
    assert o["renewable_ml"][0, :, -1].min() > 0


def test_a_rule_never_asks_more_than_a_battery_can_do():
    last = list(settings.ladder(CFG["net_zero"]).values())[-1]
    o = simulate_with(last, groups(["farm_machines"]))
    clean = sum(o["sales"][k] for k in ("battery", "swap", "hydrogen"))[0, 0]
    top = REG["vehicle_costs"]["value"]["farm_machines"]["suits"][1]
    assert clean[-1] <= max(top, REG["hydrogen"]["value"]["suits"]) and o["sales"]["battery"][0, 0, -1] <= top + 1e-9
