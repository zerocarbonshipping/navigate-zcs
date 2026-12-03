# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""The expectation of a Fleet node, read by the fleet, fuel and bunker domains."""

from __future__ import annotations

from itertools import product
from typing import TYPE_CHECKING

import numpy as np

from navigate.core.enum_ import BunkerScopeID, FuelTypeID
from navigate.core.expectations._expectation import _Expectation

if TYPE_CHECKING:
    from collections.abc import Collection


class FleetExpectation(_Expectation):
    """Fleet-wide vessel counts, uptakes and spare fuel per fuel type."""

    def __init__(self, length: int, vessel_names: Collection[str]) -> None:
        super().__init__(length)

        self.count = self._paths(product(vessel_names, BunkerScopeID))  # vessels

        # one row per vessel, one column per time step
        self.uptakes = np.zeros((len(vessel_names), length))  # -

        self.fuel_type_spare = self._values(FuelTypeID)  # GJ/year

    def reset_fuel_type_spare(self) -> None:
        """Zero the spare fuel per fuel type, summed anew each step."""
        self.fuel_type_spare = self._values(FuelTypeID)
