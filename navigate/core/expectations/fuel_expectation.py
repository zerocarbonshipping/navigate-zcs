# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""The expectation of a Fuel node, written by the fuel domain for the bunkering LP."""

from __future__ import annotations

from navigate.core.expectations._expectation import _Expectation


class FuelExpectation(_Expectation):
    """The supply of a produced fuel, in tiers, from all its producers' plants."""

    def __init__(self, length: int) -> None:
        super().__init__(length)

        # per time step, one tier per cohort of plants guaranteed to produce then, the
        # tiers of a step summing to the producers' guaranteed production
        self.supply_capacity = self._step_arrays()  # t/year
        self.supply_cost = self._step_arrays()  # currency/t
