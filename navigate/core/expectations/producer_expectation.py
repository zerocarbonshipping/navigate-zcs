# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
The expectation of a Producer node: its export shares, feed and entry offers.

The fuel domain writes every field but one: the bunkering LP, which clears the entry
offers, writes what its solutions take from them.
"""

from __future__ import annotations

from itertools import product
from typing import TYPE_CHECKING

import numpy as np

from navigate.core.expectations._expectation import _Expectation

if TYPE_CHECKING:
    from collections.abc import Collection


class ProducerExpectation(_Expectation):
    """Export shares, feed, entry offers and entry demand of a whole producer."""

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
        plant_feeds = list(product(plant_names, feed_names))

        # per fuel, then per port
        self.export_share = {name: self._paths(port_names) for name in fuel_names}  # -

        self.plant_feed_consumption = self._values(plant_feeds)  # t/year, one plant
        self.feed_gap = self._paths(feed_names, default=np.inf)  # t/year

        # the entry offer of each plant type at each step: the most plants of it that
        # can still be ordered and are in service then, and the production, feed use
        # and cost of one plant of the vintage delivered then
        self.entry_count = self._paths(plant_names)  # plants
        self.entry_production = self._paths(plant_names)  # t/year, one plant
        self.entry_feed_conversion = self._paths(plant_feeds)  # t/t
        self.entry_cost = self._paths(plant_names, default=np.inf)  # currency/t

        # what the entry offers of all plant types share at each step: the plants
        # that can still be ordered and are in service then, and the gap of each feed
        self.entry_development = self._path()  # plants
        self.entry_feed_gap = self._paths(feed_names, default=np.inf)  # t/year

        # the fuel the expected bunkering of each step takes from the entry offers,
        # summed over the plant types of each fuel, which the producer plans its
        # plants on
        self.entry_demand = self._paths(fuel_names)  # t/year
