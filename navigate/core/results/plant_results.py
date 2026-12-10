# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""PlantResults, the output storage of the Plant node."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import numpy as np

from navigate.core.results.base_results import BaseResults, Unit, result

if TYPE_CHECKING:
    from navigate.core.results.results_context import ResultsContext
    from navigate.util.types_ import FloatArray


@dataclass(eq=False, repr=False)
class PlantResults(BaseResults):
    """Production cost, site capex factor and well-to-tank emissions of one plant."""

    # cost of the fuel produced
    investment_cost: FloatArray = result(Unit.CURRENCY_PER_TON)
    instantaneous_cost: FloatArray = result(Unit.CURRENCY_PER_TON)

    # the factor on the capital cost of the next plant of the type ordered
    site_capex_factor: FloatArray = result(Unit.DIMENSIONLESS)

    # well-to-tank emissions per ton of fuel: the emissions are written, their
    # CO2-equivalents computed from them
    investment_wtt: dict[str, FloatArray] = field(init=False)
    instantaneous_wtt: dict[str, FloatArray] = field(init=False)

    equivalent_investment_wtt: dict[str, FloatArray] = result(Unit.TCO2E_PER_TON)
    equivalent_instantaneous_wtt: dict[str, FloatArray] = result(Unit.TCO2E_PER_TON)

    def initialize(self, context: ResultsContext) -> None:
        """
        Allocate the plant results' storage.

        Parameters
        ----------
        context
            Timeline, fuels and emissions of the run.
        """
        self.context = context
        emissions = context.emissions

        self.investment_cost = self._default_array(default=np.nan)
        self.instantaneous_cost = self._default_array(default=np.nan)
        self.site_capex_factor = self._default_array(default=np.nan)

        self.investment_wtt = self._default_dict(emissions, default=np.nan)
        self.instantaneous_wtt = self._default_dict(emissions, default=np.nan)
