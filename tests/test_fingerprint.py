import pytest

from onsite.__main__ import assumptions
from onsite.energy.fingerprint import GAS, HEAVY, OFFROAD, offroad_from_n2o, solve_fuels

F = assumptions()["emission_factors"]


def gases(**tj):
    return [sum(v * F[k][g] for k, v in tj.items()) for g in ("co2", "ch4", "n2o")]


def test_recovers_single_fuel():
    fuels, _, grade = solve_fuels(*gases(diesel_offroad=1000), F)
    assert grade == "good" and fuels == {OFFROAD: pytest.approx(1000)}


def test_recovers_known_mix():
    fuels, _, _ = solve_fuels(
        *gases(diesel_offroad=1000, diesel_rail_heavy_road=400, natural_gas=900), F)
    assert fuels[OFFROAD] == pytest.approx(1000, rel=.1)
    assert fuels[HEAVY] == pytest.approx(400, rel=.1)
    assert fuels[GAS] == pytest.approx(900, rel=.1)


def test_process_emissions_are_rejected():
    assert solve_fuels(376000, 48, 20, F)[2] == "no_fit"


def test_fugitive_gas_does_not_change_coal_estimate():
    co2, _, n2o = gases(diesel_offroad=1000)
    assert offroad_from_n2o(co2 + 5000, n2o, F) == pytest.approx(1000)


# Published company diesel (IEEFA, April 2026) against the sum of facility estimates.
@pytest.mark.parametrize("n2o,published_ml", [
    ([1443, 1316, 963, 964], 595),   # BHP Mitsubishi Alliance
    ([737, 523, 289], 196),          # Stanmore
])
def test_back_test_against_company_totals(n2o, published_ml):
    assert sum(n2o) / F[OFFROAD]["n2o"] / 38.6 == pytest.approx(published_ml, rel=.05)
