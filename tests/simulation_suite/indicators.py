# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
The fixed indicators the simulation suite reports for every deck.

An indicator reduces one result of the results file (docs/reference_manual/
results_file.md) to one series per key: it sums the result's series over the
nodes and keys it does not keep, each weighted by a second result where it has
one, and divides by the summed weights where its unit is intensive.
"""

from __future__ import annotations

import functools
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import pandas as pd

# units of quantities that do not add up; a unit "x/y" does not either, unless it
# is a quantity per year
INTENSIVE_UNITS = {"-", "knots", "years", "measure"}


@dataclass(frozen=True)
class Indicator:
    """One result of a deck summed to one series per key."""

    name: str
    unit: str
    kind: str
    attribute: str
    # the level of the series it keeps: node, key1 or key2
    by: str
    # a result of the same kind, matched on node and key1, that weights each value
    weight: str | None = None
    # whether a value is weighted by the weight the time step started from, the one
    # written at the date before
    weight_at_step_start: bool = False


FLEET_STOCK = Indicator(
    name="fleet stock",
    unit="vessels",
    kind="fleet",
    attribute="existing_vessels",
    by="node",
)
FUEL_USE = Indicator(
    name="fuel use",
    unit="GJ/year",
    kind="global",
    attribute="consumed_energy",
    by="key1",
)

INDICATORS = (
    FLEET_STOCK,
    FUEL_USE,
    Indicator(
        name="fuel price",
        unit="currency/t",
        kind="port",
        attribute="bunker_price",
        by="key1",
        weight="bunker_mass",
    ),
    Indicator(
        name="compliance price",
        unit="currency/tCO2e",
        kind="regulation",
        attribute="flexibility_cost",
        by="node",
    ),
    Indicator(
        name="mean speed",
        unit="knots",
        kind="fleet",
        attribute="actual_speed",
        by="node",
    ),
    Indicator(
        name="newbuilds",
        unit="vessels/year",
        kind="fleet",
        attribute="newbuilds",
        by="node",
    ),
    # a retrofit uptake is a share of the vessels of its type before the step's
    # scrapping, conversions and newbuilds, so those vessels count it
    Indicator(
        name="retrofits",
        unit="vessels/year",
        kind="fleet",
        attribute="retrofit_technology_uptake",
        by="key2",
        weight="existing_vessels",
        weight_at_step_start=True,
    ),
    Indicator(
        name="conversions",
        unit="vessels/year",
        kind="fleet",
        attribute="fuel_conversions",
        by="node",
    ),
    Indicator(
        name="fuel production",
        unit="GJ/year",
        kind="global",
        attribute="production_energy",
        by="key1",
    ),
    Indicator(
        name="plant development",
        unit="plants/year",
        kind="producer",
        attribute="development",
        by="node",
    ),
    Indicator(
        name="booking error",
        unit="GJ/year",
        kind="global",
        attribute="booking_error",
        by="key1",
    ),
    Indicator(
        name="over-burned energy",
        unit="GJ/year",
        kind="global",
        attribute="overburned_energy",
        by="key1",
    ),
    Indicator(
        name="EPC capacity",
        unit="currency/year",
        kind="producer",
        attribute="epc_capacity",
        by="node",
    ),
    Indicator(
        name="EPC utilization",
        unit="-",
        kind="producer",
        attribute="epc_utilization",
        by="node",
    ),
    Indicator(
        name="EPC slot price",
        unit="-",
        kind="producer",
        attribute="epc_slot_price",
        by="node",
    ),
)

# the indicators the oil price probe follows
PROBED = (FLEET_STOCK, FUEL_USE)


@dataclass(frozen=True)
class Results:
    """The series of one run, a row per series and a column per date, and units."""

    # indexed by kind, node, attribute, key1 and key2
    series: pd.DataFrame
    units: dict[str, str]

    @functools.cached_property
    def kinds(self) -> pd.Index:
        return self.series.index.get_level_values("kind")

    @functools.cached_property
    def attributes(self) -> pd.Index:
        return self.series.index.get_level_values("attribute")

    @functools.cached_property
    def indicators(self) -> dict[Indicator, pd.DataFrame]:
        """Every indicator of the run, a row per key and a column per date."""
        return {indicator: calculate(indicator, self) for indicator in INDICATORS}

    def select(self, kind: str, attribute: str) -> pd.DataFrame:
        """Return the series of one result of a kind, indexed by node, key1 and key2."""
        selected = self.series[(self.kinds == kind) & (self.attributes == attribute)]
        return selected.droplevel(["kind", "attribute"])


def calculate(indicator: Indicator, results: Results) -> pd.DataFrame:
    """Return an indicator of one run, a row per key and a column per date."""
    values = results.select(indicator.kind, indicator.attribute)

    if indicator.weight is None:
        return values.groupby(level=indicator.by).sum(min_count=1)

    # the writer leaves out a series that is 0 throughout, so a missing weight is 0
    weights = results.select(indicator.kind, indicator.weight)

    if indicator.weight_at_step_start:
        weights = weights.shift(1, axis="columns")

    matched = weights.droplevel("key2").reindex(values.index.droplevel("key2"))
    matched = matched.fillna(0.0).set_axis(values.index)

    weighted = (values * matched).groupby(level=indicator.by).sum(min_count=1)

    # a sum weighted by an extensive quantity, such as vessels, adds up; an
    # intensive one, such as a price, is a mean over the weights
    if is_extensive(indicator.unit):
        return weighted

    # every weight counts, also one whose value was left out for being 0 throughout
    totals = weights.groupby(level=indicator.by).sum()
    weighted = weighted.reindex(index=totals.index, fill_value=0.0)

    return weighted / totals


def is_extensive(unit: str) -> bool:
    """Whether quantities of a unit add up, so that a series left out is 0."""
    if unit in INTENSIVE_UNITS:
        return False

    return "/" not in unit or unit.endswith("/year")
