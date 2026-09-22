"""Pure arithmetic for the AFC 1936 economy model.

The HOI4 scripts mirror these calculations, while this module provides a
stable seam for regression tests and offline calibration.
"""

from dataclasses import dataclass


FACTORY_LABOR = 200_000
FACTORY_VALUE_M = 460.0
CORE_PERSON_VALUE = 68.0
AFRICA_PERSON_VALUE = 15.0


def labor_factor(population: int, factories: int) -> float:
    if factories <= 0:
        return 0.0
    ratio = max(0, population) / (FACTORY_LABOR * factories)
    if ratio < 1.0:
        return ratio
    return min(1.20, 1.0 + 0.40 * (ratio - 1.0))


def non_core_capture(compliance: float, is_core: bool) -> float:
    if is_core:
        return 1.0
    return max(0.25, min(0.50, 0.25 + 0.25 * compliance / 100.0))


@dataclass(frozen=True)
class StateEconomy:
    population: int
    factories: int
    person_value: float = CORE_PERSON_VALUE
    industrial_productivity: float = 1.0
    compliance: float = 0.0
    is_core: bool = True

    @property
    def utilization(self) -> float:
        return labor_factor(self.population, self.factories)

    @property
    def effective_factories(self) -> float:
        return self.factories * self.utilization * self.industrial_productivity

    @property
    def local_gdp_m(self) -> float:
        population_gdp = self.population * self.person_value / 1_000_000
        factory_gdp = (
            self.factories
            * FACTORY_VALUE_M
            * self.utilization
            * self.industrial_productivity
        )
        return population_gdp + factory_gdp

    @property
    def captured_gdp_m(self) -> float:
        return self.local_gdp_m * non_core_capture(self.compliance, self.is_core)

    @property
    def captured_factories(self) -> float:
        return self.effective_factories * non_core_capture(self.compliance, self.is_core)


def country_industrial_factor(states: list[StateEconomy]) -> float:
    raw_factories = sum(state.factories for state in states)
    if raw_factories <= 0:
        return 1.0
    return sum(state.captured_factories for state in states) / raw_factories
