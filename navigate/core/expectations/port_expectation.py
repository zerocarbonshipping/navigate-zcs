# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""The expectation of a Port node, read by the bunkering LP and the fuel domain."""

from __future__ import annotations

from itertools import product
from typing import TYPE_CHECKING

import numpy as np

from navigate.core.expectations._expectation import _Expectation

if TYPE_CHECKING:
    from collections.abc import Collection


class PortExpectation(_Expectation):
    """The fuels a port sells, their limits, costs and emissions, and shore power."""

    def __init__(
        self, length: int, fuel_names: Collection[str], emission_names: Collection[str]
    ) -> None:
        super().__init__(length)

        fuel_emissions = list(product(fuel_names, emission_names))

        # whether the port sells each fuel: it allows bunkering it and, for a fuel
        # from producers, a producer exports it there
        self.on_sale = self._flag_paths(fuel_names)

        self.handling_cost = self._paths(fuel_names)  # currency/t
        self.bunkering_limit = self._paths(fuel_names, default=np.inf)  # t/year

        # what of the limit the vessels left in the existing bunkering, written where
        # the limit is finite
        self.spare_bunkering_limit = self._paths(fuel_names, default=np.inf)  # t/year

        self.fuel_price = self._paths(fuel_names, default=np.nan)  # currency/t
        self.fuel_wtt = self._paths(fuel_emissions, default=np.nan)  # t/t

        # the WTT of a ton bunkered: the port's own where it sets one, else that of
        # the fuel's market
        self.bunker_wtt = self._paths(fuel_emissions)  # t/t

        self.shore_power_price = self._path()  # currency/GJ
        self.shore_power_availability = self._path()  # -
        self.shore_power_wtt = self._paths(emission_names)  # t/GJ
