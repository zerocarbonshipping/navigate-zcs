# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
The expectation of a Producer node: its export shares, feed, orders and EPC sector.

The fuel domain writes every field but three: the expected bunkering LP, which decides
the producer's orders and its EPC sector's investment, writes them and the price of
the sector's slots at each date it holds.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from navigate.core.expectations._expectation import _Expectation

if TYPE_CHECKING:
    from collections.abc import Collection


class ProducerExpectation(_Expectation):
    """A producer's export shares, feed gaps, order costs, orders and EPC sector."""

    def __init__(
        self,
        length: int,
        plant_names: Collection[str],
        feedstock_names: Collection[str],
        fuel_names: Collection[str],
        port_names: Collection[str],
        process_names: Collection[str],
        idle_bands: int,
    ) -> None:
        super().__init__(length)

        feed_names = [*feedstock_names, *process_names]

        # per fuel, then per port
        self.export_share = {name: self._paths(port_names) for name in fuel_names}  # -

        # the feed the plants in service and in the pipeline leave of each limit
        self.feed_gap = self._paths(feed_names, default=np.inf)  # t/year

        # per plant type and held date of the expected bunkering it is ordered at,
        # what a ton of the plants ordered then costs to run and deliver at each step
        self.order_cost = self._path_lists(plant_names, length)  # currency/t

        # the capacity of each plant type the expected bunkering of a step orders then
        self.orders = self._paths(plant_names)  # t/year

        # the EPC sector's capacity at each step, from the last commitment on; INF
        # without a sector
        self.epc_capacity = self._path(default=np.inf)  # currency/year

        # per step, what a unit of capacity a year costs to add, and the slope of the
        # slots' tier adders, both shares of capital
        self.epc_investment_cost = self._path()  # -
        self.epc_tier_slope = self._path()  # -

        # per held date of the expected bunkering, the share of capacity its gap keeps
        # with nothing idle, and what a unit of each idle band's capacity held idle
        # over the gap costs of the next capacity
        self.epc_kept = self._path()  # -
        self.epc_idle_loss = self._path_list(idle_bands)  # -

        # the investment and slot price the expected bunkering foresees at each step
        self.epc_investment = self._path()  # currency/year/year
        self.epc_slot_price = self._path(default=np.nan)  # -
