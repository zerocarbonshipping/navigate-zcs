# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""The expectation of a Regulation node, read by the bunkering LP and policy layer."""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING

import numpy as np

from navigate.core.expectations._expectation import _Expectation

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping

    from navigate.core.nodes.route import Route
    from navigate.core.nodes.vessel import Vessel


class RegulationExpectation(_Expectation):
    """What a regulation gives the bunkering LP per vessel and gets back from it."""

    def __init__(
        self,
        length: int,
        emission_names: Collection[str],
        routes: Mapping[str, Route],
        vessels: Mapping[str, Vessel],
    ) -> None:
        super().__init__(length)

        port_names = [port.name for route in routes.values() for port in route.ports]
        legs = [leg for route in routes.values() for leg in route.get_leg_keys()]

        vessel_ports: list[tuple[str, str]] = []
        vessel_legs: list[tuple[str, tuple[str, str]]] = []
        vessel_fuel_emissions: list[tuple[str, str, str]] = []
        vessel_converter_fuels: list[tuple[str, str, str]] = []
        vessel_converter_fuel_emissions: list[tuple[str, str, str, str]] = []

        for vessel_name, vessel in vessels.items():
            for port in vessel.route.distinct_ports:
                vessel_ports.append((vessel_name, port.name))

            for leg in vessel.route.get_leg_keys():
                vessel_legs.append((vessel_name, leg))

            for fuel_name in vessel.usable_fuels:
                for emission_name in emission_names:
                    key = (vessel_name, fuel_name, emission_name)
                    vessel_fuel_emissions.append(key)

            for converter_name, burned in vessel.fuels_per_converter.items():
                for fuel_name in burned:
                    fuel_key = (vessel_name, converter_name, fuel_name)
                    vessel_converter_fuels.append(fuel_key)

                    for emission_name in emission_names:
                        key = (*fuel_key, emission_name)
                        vessel_converter_fuel_emissions.append(key)

        per_vessel_leg = partial(self._paths, vessel_legs)

        self.gwp = self._values(emission_names)  # tCO2e/t emission

        self.wtt = self._paths(vessel_fuel_emissions)  # tCO2e/t
        self.ttw_consumption = self._paths(vessel_converter_fuel_emissions)  # tCO2e/t
        self.ttw_slip = self._paths(vessel_converter_fuel_emissions)  # tCO2e/t

        # the threshold adjustment rewrites the spend coefficients at its LP's step
        self.emission_coefficient = self._paths(vessel_converter_fuels)  # tCO2e/t
        self.spend_coefficient = self._paths(vessel_converter_fuels)  # tCO2e/t

        self.shore_power_emission_coefficient = self._paths(port_names)  # tCO2e/GJ
        self.shore_power_spend_coefficient = self._paths(vessel_ports)  # tCO2e/GJ

        self.remedial_cost = self._path()  # currency/tCO2e

        # a leg is keyed by the names of its departure and arrival port
        self.port_fraction = self._paths(port_names)  # -
        self.leg_fraction = self._paths(legs)  # -

        # a vessel's capacity ratio is the regulation's capacity of it over its nominal
        # capacity, 1 where the regulation sets none; written under a transport
        # measure only
        self.vessel_threshold = self._paths(vessels)  # measure
        self.vessel_capacity_ratio = self._paths(vessels)  # -
        self.vessel_measure = self._paths(vessels)  # tCO2e/year per measure

        # a vessel's allowance at its operating point, and the allowance a cargo-mile
        # on each of its legs earns it, actual and nominal, from which the bunkering LP
        # derives that of its speed bins; the threshold adjustment rewrites them at its
        # LP's step
        self.vessel_allowance = self._paths(vessels)  # tCO2e/year
        self.allowance_per_cargo_mile = per_vessel_leg()  # tCO2e/cargo-mile
        self.allowance_per_cargo_mile_nominal = per_vessel_leg()  # tCO2e/cargo-mile

        # results of the bunkering LP of each time step
        self.vessel_emissions = self._paths(vessels)  # tCO2e/year
        self.vessel_energy = self._paths(vessels)  # GJ/year
        self.vessel_remedial_units = self._paths(vessels)  # tCO2e/year
        self.pooled_remedial_units = self._path()  # tCO2e/year, the pool's total
        self.pooled_shadow_price = self._path()  # currency/tCO2e

        # NaN where the threshold adjustment does not apply
        self.adjusted_vessel_threshold = self._paths(vessels, default=np.nan)  # measure
        self.adjusted_shared_threshold = self._path(default=np.nan)  # measure (pool)
