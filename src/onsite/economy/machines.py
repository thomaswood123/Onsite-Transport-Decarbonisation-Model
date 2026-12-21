"""Off-road machine counts outside mining, from the national environment council inventory."""
from __future__ import annotations

import pandas as pd

KW_PER_HP = 0.7457


def annual_ml(inventory: pd.DataFrame, litres_per_kwh: float) -> pd.Series:
    i = inventory
    return i["count"] * i.hp * KW_PER_HP * i.load * i.hours * litres_per_kwh / 1e6
