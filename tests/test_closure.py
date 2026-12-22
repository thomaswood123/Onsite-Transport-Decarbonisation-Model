import numpy as np
import pandas as pd
import pytest

from onsite.pipeline import config
from onsite.sites import closure

CFG = config("closures")
YEARS = np.arange(2026, 2051)


def table():
    n = 40
    return pd.DataFrame({"site_id": range(n + 2), "kind": ["thermal"] * n + ["iron", "power"],
                         "low": [2030.0] * n + [2040.0, 2035.0], "mid": [2045.0] * n + [2050.0, 2035.0],
                         "high": [2062.0] * n + [2060.0, 2035.0], "size": [10.0] * n + [50.0, 1.0]})


def share(path, u=None):
    t = table()
    last = closure.last_years(t, CFG, 200, np.random.default_rng(1), 2026, u, path)
    return closure.open_share(last, YEARS)


@pytest.mark.parametrize("path", ["slow", "central", "fast"])
def test_coal_mines_add_up_to_the_output_path(path):
    want = closure.output(CFG, "thermal", YEARS, None, path)[0]
    assert share(path)[:40].mean(0) == pytest.approx(want, abs=0.02)


def test_closed_mines_stay_closed():
    s = share("central")
    assert (np.diff(s, axis=1) <= 1e-9).all()


def test_steady_keeps_coal_and_leaves_other_mines_alone():
    s = share("steady")
    assert (s[:40] == 1).all() and (s[41] == 1).all() and s[40, -1] < 1


def test_firm_dates_are_kept():
    t = table()
    t.loc[0, ["low", "mid", "high"]] = 2030.0
    last = closure.last_years(t, CFG, 200, np.random.default_rng(1), 2026, None, "slow")
    assert last[:, 0].max() == 2030


def test_random_paths_run_from_fast_to_slow():
    u = np.array([[0.0], [0.5], [1.0]])
    p = closure.output(CFG, "thermal", YEARS, u)
    for row, name in zip(p, ("fast", "central", "slow")):
        assert row == pytest.approx(closure.output(CFG, "thermal", YEARS, None, name)[0])


def test_treasury_and_official_totals_are_matched():
    """Fast: Treasury has total coal down 42 to 51% by 2035 and 71 to 74% by 2050. Slow: official
    projections have it down 15 to 26% by 2035."""
    y = np.array([2035, 2050])
    half = {k: 0.55 * closure.output(CFG, "thermal", y, None, k)[0]
            + 0.45 * closure.output(CFG, "metallurgical", y, None, k)[0] for k in ("slow", "fast")}
    assert 0.49 <= half["fast"][0] <= 0.58 and 0.26 <= half["fast"][1] <= 0.29
    assert 0.74 <= half["slow"][0] <= 0.86
