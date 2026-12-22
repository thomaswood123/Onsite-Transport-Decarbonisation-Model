"""Yearly cost of doing one diesel truck's work, with a diesel or a battery truck.

All money is A$ million in real 2026 dollars. A battery fleet may need more trucks for the same work,
so its costs are scaled up. Prices paid over the life of a truck are averaged with the buyer's own
discount rate."""
from __future__ import annotations

from dataclasses import dataclass

CHARGER_LIFE = 20


def annuity(rate: float, years: float) -> float:
    """Yearly payment that repays 1 over this many years."""
    return rate / (1 - (1 + rate) ** -years)


def levelised(path, year: int, years: int, rate: float) -> float:
    """Average of a yearly price path over a truck's life, weighted by the buyer's discount rate."""
    w = [(1 + rate) ** -(i + 1) for i in range(years)]
    return sum(path(year + i) * x for i, x in enumerate(w)) / sum(w)


@dataclass
class Truck:
    """One kind of truck in one place, per diesel truck replaced."""
    litres: float            # a year
    kwh: float               # a year, for the same work
    diesel_price: float      # capital
    maintenance: float       # a year, diesel
    maintenance_saving: float
    wear: float              # A$ per kWh
    charger: float
    extra: float
    life: int
    rate: float
    t_per_litre: float
    power: float             # A$ per MWh
    lost: float = 0.0        # output lost while one truck is switched, A$ million

    def diesel(self, year: int, fuel, carbon, capital: bool = True) -> dict[str, float]:
        """fuel(year) in A$ per litre after tax credits; carbon(year) in A$ per tonne."""
        return {
            "truck": self.diesel_price * annuity(self.rate, self.life) if capital else 0.0,
            "energy": self.litres * levelised(fuel, year, self.life, self.rate) / 1e6,
            "maintenance": self.maintenance,
            "carbon": self.litres * self.t_per_litre
            * levelised(carbon, year, self.life, self.rate) / 1e6,
            "charging": 0.0}

    def battery(self, price: float, left: float = 99) -> dict[str, float]:
        """left: years the site has to run. Costs sunk in the site must be paid back by then."""
        n = 1 + self.extra
        return {
            "truck": n * price * annuity(self.rate, self.life),
            "energy": self.kwh * (self.power / 1000 + self.wear) / 1e6,
            "maintenance": n * self.maintenance * (1 - self.maintenance_saving),
            "carbon": 0.0,
            "charging": n * self.charger * annuity(self.rate, max(1, min(CHARGER_LIFE, left))),
            "lost output": self.lost * annuity(self.rate, max(1, min(self.life, left)))}
