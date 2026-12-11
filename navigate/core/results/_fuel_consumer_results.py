# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""The results layer for the fuel consumers: the vessel, fleet and global results."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from navigate.core.enum_ import PORT_ENERGY_DEMANDS, EnergyDemandID, FuelTypeID
from navigate.core.results.base_results import BaseResults, Unit, accumulate, result

if TYPE_CHECKING:
    from collections.abc import Sequence

    from navigate.util.types_ import FloatArray, FloatLike


@dataclass(eq=False, repr=False)
class _FuelConsumerResults(BaseResults):
    """Energy demand, fuel burnt, emissions and fuel expenses of a fuel consumer."""

    # raw energy demand
    raw_energy_sea: dict[EnergyDemandID, FloatArray] = result(Unit.GJ_PER_YEAR)
    raw_energy_port: dict[EnergyDemandID, FloatArray] = result(Unit.GJ_PER_YEAR)
    raw_energy: FloatArray = result(Unit.GJ_PER_YEAR)

    # operational energy demand: after operational savings, before technology
    operational_energy_sea: dict[EnergyDemandID, FloatArray] = result(Unit.GJ_PER_YEAR)
    operational_energy_port: dict[EnergyDemandID, FloatArray] = result(Unit.GJ_PER_YEAR)
    operational_energy: FloatArray = result(Unit.GJ_PER_YEAR)

    # energy demand
    energy_sea: dict[EnergyDemandID, FloatArray] = result(Unit.GJ_PER_YEAR)
    energy_port: dict[EnergyDemandID, FloatArray] = result(Unit.GJ_PER_YEAR)
    energy: FloatArray = result(Unit.GJ_PER_YEAR)

    # the booking of the energy rows of the bunkering of the fleet as it stands, per
    # energy demand, at sea and in port: the energy booked less the energy demand,
    # the energy burnt above the energy booked, and the window up to which a row may
    # burn above it
    booking_error: dict[EnergyDemandID, FloatArray] = result(Unit.GJ_PER_YEAR)
    overburned_energy: dict[EnergyDemandID, FloatArray] = result(Unit.GJ_PER_YEAR)
    booking_window: dict[EnergyDemandID, FloatArray] = result(Unit.GJ_PER_YEAR)

    # counterfactual raw energy: the year-0 raw energy intensity times the transport
    # work performed
    baseline_energy: FloatArray = result(Unit.GJ_PER_YEAR)

    # savings: 1 less the energy over the raw energy, per energy demand, and the
    # energy intensity savings against the baseline
    saving: dict[EnergyDemandID, FloatArray] = result(Unit.DIMENSIONLESS)
    speed_energy_intensity_saving: FloatArray = result(Unit.DIMENSIONLESS)
    operational_energy_intensity_saving: FloatArray = result(Unit.DIMENSIONLESS)
    technology_energy_intensity_saving: FloatArray = result(Unit.DIMENSIONLESS)
    energy_intensity_saving: FloatArray = result(Unit.DIMENSIONLESS)

    # fuel consumed: the mass is written, the energy computed from it
    consumed_mass: dict[str, FloatArray] = field(init=False)
    consumed_energy: dict[str, FloatArray] = result(Unit.GJ_PER_YEAR)
    fuel_type_energy: dict[FuelTypeID, FloatArray] = result(Unit.GJ_PER_YEAR)
    total_consumed_energy: FloatArray = result(Unit.GJ_PER_YEAR)

    # fuel burnt in converters, per vessel fuel type and fuel; the energy is keyed by
    # (vessel fuel type, fuel)
    converter_mass: dict[FuelTypeID, dict[str, FloatArray]] = field(init=False)
    converter_energy: dict[tuple[FuelTypeID, str], FloatArray] = result(
        Unit.GJ_PER_YEAR
    )
    pilot_fuel_share: dict[FuelTypeID, FloatArray] = result(Unit.DIMENSIONLESS)

    # expenses
    fuel_expenses: dict[str, FloatArray] = result(Unit.CURRENCY_PER_YEAR)
    levy_expenses: dict[str, FloatArray] = result(Unit.CURRENCY_PER_YEAR)
    fuel_related_expenses: dict[str, FloatArray] = result(Unit.CURRENCY_PER_YEAR)
    remedial_expenses: FloatArray = result(Unit.CURRENCY_PER_YEAR)
    flexibility_expenses: FloatArray = result(Unit.CURRENCY_PER_YEAR)
    surplus_revenue: FloatArray = result(Unit.CURRENCY_PER_YEAR)
    regulation_expenses: FloatArray = result(Unit.CURRENCY_PER_YEAR)
    total_fuel_expenses: FloatArray = result(Unit.CURRENCY_PER_YEAR)
    total_fuel_related_expenses: FloatArray = result(Unit.CURRENCY_PER_YEAR)

    # CO2-equivalents under the policy's own global warming potential; a levy unit is
    # the levy collected over its rate
    remedial_units: dict[str, FloatArray] = result(Unit.TCO2E_PER_YEAR)
    levy_units: dict[str, FloatArray] = result(Unit.TCO2E_PER_YEAR)

    # emissions, keyed by emission and summed over the fuels, as the bunkering LP
    # splits fuels that burn alike between converters of different slip arbitrarily:
    # the tons of each emission are written, the CO2-equivalents computed from them;
    # the intensities are the totals per total energy consumed
    wtt: dict[str, FloatArray] = field(init=False)
    ttw: dict[str, FloatArray] = field(init=False)

    equivalent_wtt: dict[str, FloatArray] = result(Unit.TCO2E_PER_YEAR)
    intensity_total_equivalent_wtt: FloatArray = result(Unit.GCO2E_PER_MJ)

    equivalent_ttw: dict[str, FloatArray] = result(Unit.TCO2E_PER_YEAR)
    intensity_total_equivalent_ttw: FloatArray = result(Unit.GCO2E_PER_MJ)

    # the total includes the shore power emissions, which have no WTT and TTW split
    equivalent_wtw: dict[str, FloatArray] = result(Unit.TCO2E_PER_YEAR)
    total_equivalent_wtw: FloatArray = result(Unit.TCO2E_PER_YEAR)
    intensity_total_equivalent_wtw: FloatArray = result(Unit.GCO2E_PER_MJ)

    # shore power: a WTW-lumped emission per gas, unweighted and with no fuel
    # attribution
    shore_power_energy: FloatArray = result(Unit.GJ_PER_YEAR)
    shore_power_expenses: FloatArray = result(Unit.CURRENCY_PER_YEAR)
    shore_power_levy_expenses: FloatArray = result(Unit.CURRENCY_PER_YEAR)
    shore_power_emission: dict[str, FloatArray] = result(Unit.TON_PER_YEAR)

    def _initialize_fuel_consumer(
        self, regulation_names: Sequence[str], levy_names: Sequence[str]
    ) -> None:
        fuels = self.context.fuels
        emissions = self.context.emissions

        self.raw_energy_sea = self._default_dict(EnergyDemandID)
        self.raw_energy_port = self._default_dict(PORT_ENERGY_DEMANDS)

        self.operational_energy_sea = self._default_dict(EnergyDemandID)
        self.operational_energy_port = self._default_dict(PORT_ENERGY_DEMANDS)

        self.energy_sea = self._default_dict(EnergyDemandID)
        self.energy_port = self._default_dict(PORT_ENERGY_DEMANDS)

        self.booking_error = self._default_dict(EnergyDemandID)
        self.overburned_energy = self._default_dict(EnergyDemandID)
        self.booking_window = self._default_dict(EnergyDemandID)

        self.consumed_mass = self._default_dict(fuels)
        self.converter_mass = self._default_nested_dict(FuelTypeID, fuels)

        self.fuel_expenses = self._default_dict(fuels)
        self.levy_expenses = self._default_dict(fuels)
        self.remedial_expenses = self._default_array()
        self.flexibility_expenses = self._default_array()
        self.surplus_revenue = self._default_array()

        self.remedial_units = self._default_dict(regulation_names)
        self.levy_units = self._default_dict(levy_names)

        self.wtt = self._default_dict(emissions)
        self.ttw = self._default_dict(emissions)

        self.shore_power_energy = self._default_array()
        self.shore_power_expenses = self._default_array()
        self.shore_power_levy_expenses = self._default_array()
        self.shore_power_emission = self._default_dict(emissions)

    def add_fuel_consumer_results(
        self, results: _FuelConsumerResults, weight: FloatLike = 1.0
    ) -> None:
        """
        Add another fuel consumer's results into this one.

        Parameters
        ----------
        results
            Consumer results from another node.
        weight
            Weight of the other results; a scalar, or one per time step.
        """
        accumulate(self.raw_energy_sea, results.raw_energy_sea, weight)
        accumulate(self.raw_energy_port, results.raw_energy_port, weight)

        accumulate(self.operational_energy_sea, results.operational_energy_sea, weight)
        accumulate(
            self.operational_energy_port, results.operational_energy_port, weight
        )

        accumulate(self.energy_sea, results.energy_sea, weight)
        accumulate(self.energy_port, results.energy_port, weight)

        accumulate(self.booking_error, results.booking_error, weight)
        accumulate(self.overburned_energy, results.overburned_energy, weight)
        accumulate(self.booking_window, results.booking_window, weight)

        accumulate(self.consumed_mass, results.consumed_mass, weight)
        accumulate(self.converter_mass, results.converter_mass, weight)

        accumulate(self.fuel_expenses, results.fuel_expenses, weight)
        accumulate(self.levy_expenses, results.levy_expenses, weight)
        accumulate(self.remedial_expenses, results.remedial_expenses, weight)
        accumulate(self.flexibility_expenses, results.flexibility_expenses, weight)
        accumulate(self.surplus_revenue, results.surplus_revenue, weight)

        accumulate(self.remedial_units, results.remedial_units, weight)
        accumulate(self.levy_units, results.levy_units, weight)

        accumulate(self.wtt, results.wtt, weight)
        accumulate(self.ttw, results.ttw, weight)

        accumulate(self.shore_power_energy, results.shore_power_energy, weight)
        accumulate(self.shore_power_expenses, results.shore_power_expenses, weight)
        accumulate(
            self.shore_power_levy_expenses, results.shore_power_levy_expenses, weight
        )
        accumulate(self.shore_power_emission, results.shore_power_emission, weight)
