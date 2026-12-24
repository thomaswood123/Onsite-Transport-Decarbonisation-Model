import pandas as pd
import pytest

from onsite.fleet.estimate import calibrate, haul_trucks

EV = pd.DataFrame([
    ("a", "haul_trucks", 50, "whole_fleet", 1, "A"), ("b", "haul_trucks", 100, "whole_fleet", 1, "A"),
    ("c", "haul_trucks", 30, "at_least", 0, "A"),
], columns=["facility", "type", "count", "basis", "calibrate", "level"])
ML = pd.Series({"a": 100.0, "b": 160.0, "c": 20.0, "d": 52.0})
MARGIN = {"whole_fleet": 0.1}


def site(name):
    return pd.Series({"facility": name, "offroad_ml": ML[name]})


def test_calibration_is_pooled_and_ignores_partial_counts():
    cal = calibrate(EV, ML)
    assert cal["central"] == pytest.approx(260 / 150)
    assert (cal["low"], cal["high"]) == (1.6, 2.0)


def test_evidence_beats_model_and_minimum_is_respected():
    cal = calibrate(EV, ML)
    assert haul_trucks(site("a"), EV, cal, MARGIN)["central"] == 50
    assert haul_trucks(site("c"), EV, cal, MARGIN)["central"] == 30
    assert haul_trucks(site("d"), EV, cal, MARGIN)["central"] == pytest.approx(30)
