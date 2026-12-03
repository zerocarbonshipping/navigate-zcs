# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
The expectation of a Fuel node: the market of a fuel from producers.

The fuel domain writes the supply, which the bunkering LP prices; the bunkering LP
writes what its solutions leave of the supply and take from the entry offers.
"""

from __future__ import annotations

from navigate.core.expectations._expectation import _Expectation


class FuelExpectation(_Expectation):
    """A produced fuel's supply in tiers, and what bunkering leaves or takes beyond."""

    def __init__(self, length: int) -> None:
        super().__init__(length)

        # per time step, one tier per producer, plant type and step its plants were
        # decided at, of the plants in service and in the pipeline producing then
        self.supply_capacity = self._step_arrays()  # t/year
        self.supply_cost = self._step_arrays()  # currency/t

        # the fuel the expected bunkering of each step takes from the producers' entry
        # offers, summed over the producers and plant types
        self.entry_demand = self._path()  # t/year

        # the tiers' capacity the existing bunkering of each step leaves unbunkered
        self.spare_supply = self._path()  # t/year
