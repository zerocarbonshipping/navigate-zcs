# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""ProducerResults, the output storage of the Producer node."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np

from navigate.core.results._plant_aggregate_results import _PlantAggregateResults
from navigate.core.results.base_results import Unit, result

if TYPE_CHECKING:
    from collections.abc import Sequence

    from navigate.core.results.results_context import ResultsContext
    from navigate.util.types_ import FloatArray


@dataclass(eq=False, repr=False)
class ProducerResults(_PlantAggregateResults):
    """Production, feed use and availability, plant development and EPC sector."""

    # plants added to the development pipeline
    development: FloatArray = result(Unit.PLANTS_PER_YEAR, per_step=True)

    # the EPC sector's capacity over the step ending at each date, the capacity it
    # adds then, the share the plants committed take and the price an order pays
    epc_capacity: FloatArray = result(Unit.CURRENCY_PER_YEAR)
    epc_investment: FloatArray = result(Unit.CURRENCY_PER_YEAR_PER_YEAR)
    epc_utilization: FloatArray = result(Unit.DIMENSIONLESS)
    epc_slot_price: FloatArray = result(Unit.DIMENSIONLESS)

    # the limit of one producer, so there is no total over producers
    feed_constraint: dict[str, FloatArray] = result(Unit.TON_PER_YEAR)

    def initialize(
        self,
        context: ResultsContext,
        feedstock_names: Sequence[str],
        process_names: Sequence[str],
    ) -> None:
        """
        Allocate the producer results' storage.

        Parameters
        ----------
        context
            Timeline, fuels and emissions of the run.
        feedstock_names
            Names of all feedstocks in the simulation.
        process_names
            Names of all processes in the simulation.
        """
        self.context = context

        self._initialize_fuel_producer(feedstock_names, process_names)
        self._initialize_plant_aggregate()

        self.development = self._default_array()

        self.epc_capacity = self._default_array()
        self.epc_investment = self._default_array()
        self.epc_utilization = self._default_array(default=np.nan)
        self.epc_slot_price = self._default_array(default=np.nan)

        feed_names = [*feedstock_names, *process_names]
        self.feed_constraint = self._default_dict(feed_names, default=np.inf)
