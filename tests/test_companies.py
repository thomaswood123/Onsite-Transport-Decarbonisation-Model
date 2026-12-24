import pandas as pd
import pytest

from onsite.outputs import companies
from onsite.pipeline import config

NAMES, MINES = config("companies"), config("mines")


def test_operator_comes_first_and_shares_add_up():
    for site, shares in NAMES["sites"].items():
        assert sum(shares.values()) == pytest.approx(1.0), site
    marion = companies.company("MT MARION LITHIUM MANAGEMENT PTY LTD", "NPI-631540", MINES, NAMES)
    assert next(iter(marion)) == "Mineral Resources"       # runs the mine with the smaller share


def test_company_names_are_joined_and_tidied():
    who = lambda t: next(iter(companies.company(t, "x", MINES, NAMES)))
    assert who("ANGLO COAL (DAWSON MANAGEMENT) PTY LTD") == "Dhilmar"
    assert who("TT-Line Company Pty. Ltd.") == who("TT-LINE COMPANY PTY LTD") == "TT-Line"
    assert who("MURRAY ZIRCON PTY LTD") == "Murray Zircon"
    assert who("BM Alliance Coal Operations Pty Limited") == "BHP"


def test_machines_find_their_kind_of_work():
    assert companies.job("haul_trucks", {"large_haul", "mine_support"}) == "large_haul"
    assert companies.job("haul_trucks", {"pit_haul", "mine_support"}) == "pit_haul"
    assert companies.job("ug_support", {"ug_haul"}) == "ug_haul"
    assert companies.job("locomotives", {"mine_support"}) is None


def test_step_reads_the_mine_result():
    r = pd.Series({"big": True, "chance": 0.9, "option": "battery", "early": 2034, "late": 2039, "year": 2036,
                   "last_year": 2060, "main": "large_haul"})
    text, by = companies.step(r, {})
    assert text.startswith("Convert the whole mine") and "2034 and 2039" in text and by == 2036
    text, by = companies.step(r.where(r.index != "chance", 0.1)
                              .where(r.index != "last_year", 2031), {})
    assert text.startswith("Closes too soon") and by == 2031


def test_totals_add_up_the_sites():
    t = pd.DataFrame({"site_id": ["a", "b", "c"], "company": ["X", "X", "Y"], "asset": ["1", "2", "3"], "share": 1.0,
                      "others": "", "state": "WA", "kind": "Mine", "diesel_ml": [6.0, 4.0, 1.0], "last_year": 2060.0,
                      "last_known": False, "action": "", "by": None, "early": None, "late": None, "big": [True, False, False],
                      "chance": [0.9, None, None], "now_chance": None, "machines": [10.0, 5.0, 1.0], "mw_peak": 1.0,
                      "fuel2050": 0.5, "cost_m": [3.0, 0.0, 1.0],
                      **{f"{k}{y}": 1.0 for k in "zc" for y in companies.YEARS}})
    v = pd.DataFrame({"site_id": ["a", "b"], "name": "Trucks", "low": 1.0, "central": [10.0, 5.0], "high": 12.0,
                      **{f"{k}{y}": [8.0, 2.0] for k in "zc" for y in companies.YEARS[1:]}})
    facts = pd.DataFrame({"company": ["X"], "asset": "", "topic": "", "what": "", "amount": "", "year": "", "status": "",
                          "source_name": "", "url": ""})
    out = companies.tables({"assets": t, "machines": v, "plans": facts}, 5)
    x = out["co_totals"].set_index("company")
    assert list(x.index) == ["X"]                            # Y is under the size limit
    assert x.loc["X", ["diesel_ml", "e2035", "converts", "sites", "cost_m"]].tolist() == [10.0, 10.0, 1, 2, 3.0]
