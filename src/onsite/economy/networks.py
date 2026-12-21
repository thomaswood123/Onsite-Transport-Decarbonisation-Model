"""Named networks. First case: supermarket deliveries by SA2."""
from __future__ import annotations

import pandas as pd


def supermarkets(sa2: pd.DataFrame, outbound_per_week: float, a: dict) -> pd.DataFrame:
    """Weekly distribution centre to store trips by destination SA2.

    Placeholder: trips follow population until store locations are loaded. Totals are national;
    only the placement is approximate. Coles is scaled from Woolworths deliveries per site.
    """
    share = sa2.population / sa2.population.sum()
    per_site = outbound_per_week / a["woolworths_sites"]
    coles = per_site * a["coles_sites"]
    return pd.DataFrame({
        "sa2_code": sa2.sa2_code,
        "woolworths_trips_per_week": share * outbound_per_week,
        "coles_trips_per_week": share * coles,
        "coles_trips_low": share * coles * (1 - a["coles_margin"]),
        "coles_trips_high": share * coles * (1 + a["coles_margin"]),
    })
