# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
The expectation of a Producer node: its export shares, feed and orders.

The fuel domain writes every field but one: the expected bunkering LP, which decides
the producer's orders, writes them for every step of its horizon.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from navigate.core.expectations._expectation import _Expectation

if TYPE_CHECKING:
    from collections.abc import Collection


class ProducerExpectation(_Expectation):
    """A producer's export shares, feed gaps, ordering slots, order costs and orders."""

    def __init__(
        self,
        length: int,
        plant_names: Collection[str],
        feedstock_names: Collection[str],
        fuel_names: Collection[str],
        port_names: Collection[str],
        process_names: Collection[str],
    ) -> None:
        super().__init__(length)

        feed_names = [*feedstock_names, *process_names]

        # per fuel, then per port
        self.export_share = {name: self._paths(port_names) for name in fuel_names}  # -

        # the feed the plants in service and in the pipeline leave of each limit
        self.feed_gap = self._paths(feed_names, default=np.inf)  # t/year

        # the plants the producer may order at each step, over the step, for all its
        # plant types together
        self.ordering_slots = self._path()  # plants

        # per plant type and step it is ordered at, what a ton of the plants ordered
        # then costs to run and deliver at each step
        self.order_cost = self._path_lists(plant_names, length)  # currency/t

        # the capacity of each plant type the expected bunkering of a step orders then
        self.orders = self._paths(plant_names)  # t/year
