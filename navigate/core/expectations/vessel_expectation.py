# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""The expectation of a Vessel node, read by the fleet, the bunkering LP and policy."""

from __future__ import annotations

from functools import partial
from itertools import product
from typing import TYPE_CHECKING

import numpy as np

from navigate.core.enum_ import PORT_ENERGY_DEMANDS, EnergyDemandID, ExpenseID
from navigate.core.expectations._expectation import _Expectation

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping

    from navigate.core.expectations.last_plan import LastPlan
    from navigate.core.expectations.speed_bins import SpeedBins
    from navigate.core.nodes.route import Route
    from navigate.util.types_ import FloatArray


class VesselExpectation(_Expectation):
    """Voyage, energy, bunkering and investment paths of one vessel of the type."""

    def __init__(
        self,
        length: int,
        route: Route,
        usable_fuel_names: Collection[str],
        fuels_per_converter: Mapping[str, Collection[str]],
        emission_names: Collection[str],
    ) -> None:
        super().__init__(length)

        conditions = len(route.get_conditions())
        legs = len(route.get_legs())
        port_calls = len(route.ports)

        # paths per energy demand type and per sailing condition, leg or port call
        per_condition = partial(self._path_lists, EnergyDemandID, conditions)
        per_leg = partial(self._path_lists, EnergyDemandID, legs)
        per_port_call = partial(self._path_lists, PORT_ENERGY_DEMANDS, port_calls)

        # NaN until the first step sets them
        unset = partial(self._values, default=np.nan)

        usable_fuel_emissions = list(product(usable_fuel_names, emission_names))

        # each converter with each fuel it burns, and for the TTW each emission too
        converter_fuels: list[tuple[str, str]] = []
        converter_fuel_emissions: list[tuple[str, str, str]] = []

        for converter_name, burned in fuels_per_converter.items():
            for fuel_name in burned:
                converter_fuels.append((converter_name, fuel_name))

                for emission_name in emission_names:
                    key = (converter_name, fuel_name, emission_name)
                    converter_fuel_emissions.append(key)

        self.voyages = self._path()  # voyages/year

        self.cargo_miles = self._path()  # cargo-miles/year
        self.cargo_miles_leg = self._path_list(legs)  # cargo-miles/year
        self.cargo_miles_leg_nominal = self._path_list(legs)  # cargo-miles/year

        # per time step, the cargo-miles on each leg of the work the latest bunkering
        # LP of the step sailed (transfer_cargo_miles); written for a vessel type in
        # the LP only
        self.cargo_miles_leg_sailed = self._path_list(legs)  # cargo-miles/year
        self.cargo_miles_leg_nominal_sailed = self._path_list(legs)  # cargo-miles/year

        # under speed management, the unclipped mean speed of the bins the existing
        # bunkering sailed (SpeedBins), which sets the speeds the next step starts at;
        # NaN where the vessel sailed no bins
        self.speed_mean_unclipped = np.nan  # knots

        # the sea miles over the sea time in each condition
        self.speeds_condition = self._path_list(conditions)  # knots

        # the operating points at the mean speeds the vessel can move to in the
        # time-step, of which the operating point is a mix; None where it has none
        self.speed_bins: SpeedBins | None = None

        # the mix groups and the operation of the latest expected bunkering, at which
        # the energy rows of the bunkering LPs after it are booked; None where it held
        # no vessel of the type in service
        self.last_plan: LastPlan | None = None

        # per time step, the share of the work the operating point does in a year
        # that the latest bunkering LP of the step moved to each speed bin, in the
        # order of the bins it solved with; the rest stays at the operating point.
        # Zero for a bin it could not move work to: one the operating point sails
        # the whole year, and one the time-step's year may not sail. Empty where the
        # vessel had no bins. At a skipped date, the line between the held dates that
        # held the type where it is counted, and zero elsewhere. The shares of a
        # time-step before the current one pair with the bins of that time-step,
        # which speed_bins no longer holds
        self.moved_work_shares = self._step_arrays()  # fraction

        self.time_sea_condition = self._path_list(conditions)  # days/year
        self.time_port = self._path_list(port_calls)  # days/year

        # converter output, at sea per condition and per leg, in port per port call
        self.raw_energy_sea_condition = per_condition()  # GJ/year
        self.raw_energy_port = per_port_call()  # GJ/year

        self.operational_energy_sea_condition = per_condition()  # GJ/year
        self.operational_energy_sea_leg = per_leg()  # GJ/year
        self.operational_energy_port = per_port_call()  # GJ/year

        self.operational_saving_fraction_sea = self._values(EnergyDemandID)  # -
        self.operational_saving_fraction_port = self._values(PORT_ENERGY_DEMANDS)  # -

        self.energy_sea_condition = per_condition()  # GJ/year
        self.energy_sea_leg = per_leg()  # GJ/year
        self.energy_port = per_port_call()  # GJ/year

        # the energy the bunkering LP books at the operating point, from which its
        # energy rows take the moved work's terms (booking in navigate.simulation.fleet)
        self.booked_energy_sea_leg = per_leg()  # GJ/year
        self.booked_energy_port = per_port_call()  # GJ/year

        # per year a bunkering LP holds, written before it is built, the bounds of its
        # energy rows, at sea per leg and in port per port call: the energy each
        # needs, and the window above that need up to which it may burn
        self.energy_need_sea = per_leg()  # GJ/year
        self.energy_need_port = per_port_call()  # GJ/year
        self.energy_window_sea = per_leg()  # GJ/year
        self.energy_window_port = per_port_call()  # GJ/year

        # written with the bounds: the most a mix group saves beyond the mean vessel the
        # row is booked at, against which a group's own booking is read at the solution
        self.largest_own_credit_sea = per_leg()  # GJ/year
        self.largest_own_credit_port = per_port_call()  # GJ/year

        # whether the latest expected bunkering held the vessel type at the date, and
        # so set the prices and energies below there; unset at a skipped date, where
        # they lie on the line between the held dates that held the type
        self.in_expected_bunkering = self._flag_path()

        # energy conservation, at sea per leg, in port per port call: its price and
        # the energy fuel and shore power delivered, and the price of the shore-power
        # limit per port call; zero at a date without the vessel type
        self.energy_conservation_pi_sea = per_leg()  # currency/GJ
        self.energy_conservation_pi_port = per_port_call()  # currency/GJ
        self.energy_delivered_sea = per_leg()  # GJ/year
        self.energy_delivered_port = per_port_call()  # GJ/year
        self.shore_power_limit_pi_port = self._path_list(port_calls)  # currency/GJ

        # the price of the allowance an actual and a nominal cargo-mile on each leg
        # earns the vessel under the regulations: zero or negative, and zero at a
        # date without the vessel type, or without a regulation of its term
        self.allowance_pi_leg = self._path_list(legs)  # currency/cargo-mile
        self.allowance_pi_leg_nominal = self._path_list(legs)  # currency/cargo-mile

        self.effective_lhv = unset(converter_fuels)  # GJ/t
        self.ttw_consumption = unset(converter_fuel_emissions)  # t/t
        self.ttw_slip = unset(converter_fuel_emissions)  # t/t

        # the vessel's means over its converters
        self.mean_effective_lhv = unset(usable_fuel_names)  # GJ/t
        self.mean_ttw_consumption = unset(usable_fuel_emissions)  # t/t
        self.mean_ttw_slip = unset(usable_fuel_emissions)  # t/t

        self.spend_energy = self._values(fuels_per_converter)  # GJ/year of fuel

        # what the expected bunkering supplies, and its fuel and policy expenses
        self.total_energy = self._path()  # GJ/year of fuel and shore power
        self.expenses = self._paths(ExpenseID)  # currency/year

        self.shore_power_potential_port = self._path_list(port_calls)  # GJ/year
        self.shore_power_limit_port = self._path_list(port_calls)  # GJ/year

        self.asset_charter_npv = self._path()  # currency
        self.capex_npv = self._path()  # currency
        self.asset_charter_rate = self._path()  # currency/year
        self.freight_rate = self._path()  # currency/cargo-mile
        self.technology_charter_rate = self._path()  # currency/year

        # what the bunkering LP charges for a ship-year of the type, of which a slower
        # speed bin takes more for the same work: the charter of one more vessel plus
        # the offset below; written where the vessel has speed bins
        self.ship_year_cost = self._path()  # currency/year

        # what a ship-year costs beyond the charter where the fleet takes the route's
        # speed as optimal, calibrated once, at the first time-step the expected
        # bunkering of the time-step's year holds the vessel; NaN until then, and where
        # the fleet does not take the route's speed as optimal
        self.ship_year_cost_offset = np.nan  # currency/year

        # per time step, the capital a vessel ordered then ties up each year in service
        self.tied_capital = [self._path() for _ in range(length)]  # currency

    def reset_expected_bunkering(self) -> None:
        """
        Clear everything the expected bunkering writes, before each of its projections.

        The prices, the energies and the expenses return to zero, so that a vessel
        type outside the LP of a date keeps nothing an earlier projection wrote there.
        """
        for path in self.list_expected_bunkering_paths():
            path[:] = 0.0

        self.in_expected_bunkering[:] = False

    def list_expected_bunkering_paths(self) -> list[FloatArray]:
        """
        List the paths of the rates and prices the expected bunkering writes.

        ``reset_expected_bunkering`` clears them, and the bunkering carries them to
        the dates its LP skipped (navigate.simulation.bunker). Both read this list,
        so a path added here is cleared and carried to the skipped dates alike.

        Returns
        -------
        list[FloatArray]
            Every path of the energy, the expenses, the energies delivered and the
            prices of energy conservation, the shore-power limits and the allowance.
        """
        paths = [self.total_energy, *self.expenses.values()]

        per_demand = (
            self.energy_conservation_pi_sea,
            self.energy_conservation_pi_port,
            self.energy_delivered_sea,
            self.energy_delivered_port,
        )

        for paths_per_demand in per_demand:
            for path_list in paths_per_demand.values():
                paths.extend(path_list)

        paths.extend(self.shore_power_limit_pi_port)
        paths.extend(self.allowance_pi_leg)
        paths.extend(self.allowance_pi_leg_nominal)

        return paths

    def reset_spend_energy(self) -> None:
        """Zero the energy each converter spent."""
        self.spend_energy = self._values(self.spend_energy)
