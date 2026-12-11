# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""The fleet and vessel results written at each time step."""

from __future__ import annotations

from itertools import chain
from typing import TYPE_CHECKING

import numpy as np

from navigate.simulation.fleet._composition import get_count, iterate_in_service
from navigate.simulation.fleet._technology_mix import calculate_average_mix
from navigate.simulation.fleet.booking import (
    calculate_booking_errors,
    sum_booking_windows,
)
from navigate.simulation.fleet.power import get_total_power_capacity
from navigate.util import average_yearly_flow

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Mapping, Sequence

    from navigate.core.enum_ import EnergyDemandID
    from navigate.core.expectations import VesselExpectation
    from navigate.core.nodes.fleet import Fleet
    from navigate.core.nodes.vessel import Vessel
    from navigate.util.types_ import FloatArray


def record_fleet_results(fleet: Fleet, timeline: FloatArray, idx: int) -> None:
    """
    Transfer the fleet's expenses, weighted age, fuel-type capacity, counts and uptake.

    The increment-based cost transfers need the live cohort composition. Output-only
    results aggregation happens in navigate.simulation.fleet.post_process after the
    simulation.

    Parameters
    ----------
    fleet
        Fleet whose results are recorded.
    timeline
        Simulation timeline, in years.
    idx
        Current time-step index.
    """
    time = timeline[idx]

    _transfer_increment_expenses(fleet, time, idx)
    _transfer_weighted_age(fleet, time, idx)
    _transfer_fuel_type_capacity(fleet, idx)
    _transfer_existing_vessels(fleet, idx)
    _transfer_technology_uptake(fleet, idx)


def _transfer_increment_expenses(fleet: Fleet, time: float, idx: int) -> None:
    """
    Transfer the running vessel expenses per increment.

    Includes the instantaneous charter rate, remaining tied-up capital, and
    the carried technology charge. The tied-up capital is averaged over the ages
    from the cohort's youngest vessel to its oldest. The technology charge is the
    levelized analogue of the asset charter rate for the cohort's installed
    technologies.

    Parameters
    ----------
    fleet
        Fleet whose increment expenses are transferred.
    time
        Current time, in years.
    idx
        Current time-step index.
    """
    results = fleet.results

    for vessel, increments in zip(fleet.vessels, fleet.increments, strict=True):
        expectation = vessel.expectation

        for increment in increments:
            origin = increment.origin
            youngest = increment.youngest_age(time)
            oldest = increment.oldest_age(time)
            count = increment.count

            # the increment bears the costs of a vessel built at its origin
            tied_capital_flow = expectation.tied_capital[origin]

            asset_charter_rate = expectation.asset_charter_rate[origin]
            tied_capital = average_yearly_flow(tied_capital_flow, youngest, oldest)
            technology_charter_rate = increment.technology_charter_rate

            results.vessel_expenses[idx] += asset_charter_rate * count
            results.vessel_tied_capital[idx] += tied_capital * count
            results.technology_expenses[idx] += technology_charter_rate * count


def _transfer_weighted_age(fleet: Fleet, time: float, idx: int) -> None:
    """
    Transfer the power-weighted average fleet age per fuel type.

    Stored as separate numerator (age * count * power) and denominator
    (count * power) sums, each cohort's vessels at their mean age.

    Parameters
    ----------
    fleet
        Fleet whose weighted age is transferred.
    time
        Current time, in years.
    idx
        Current time-step index.
    """
    results = fleet.results

    for v, vessel in enumerate(fleet.vessels):
        increments = fleet.increments[v]
        fuel_type = vessel.primary_fuel_type
        power = get_total_power_capacity(vessel)

        vessel_years = 0.0
        for increment in increments:
            vessel_years += increment.mean_age(time) * increment.count

        numerator = vessel_years * power
        denominator = get_count(fleet, v) * power

        results.weighted_age_numerator[fuel_type][idx] += numerator
        results.weighted_age_denominator[fuel_type][idx] += denominator


def _transfer_fuel_type_capacity(fleet: Fleet, idx: int) -> None:
    """
    Transfer the energy the fleet's vessels could burn of each fuel type.

    The capacity is the energy the fleet's converters spent in the step's existing
    bunkering, counted towards each main fuel type less a dual-fuel converter's
    minimum pilot share, and towards each pilot fuel type at that minimum share.

    Parameters
    ----------
    fleet
        Fleet whose fuel-type capacity is transferred.
    idx
        Current time-step index.
    """
    capacities = fleet.results.fuel_type_capacity

    for vessel, count in iterate_in_service(fleet):
        for converter in vessel.get_converters():
            converter_energy = vessel.expectation.spend_energy[converter.name]
            fleet_energy = converter_energy * count

            # pilot fuel counts at its minimum share only: the figure tracks main
            # fuel, and counting all the energy a converter could burn as pilot
            # fuel would inflate the pilot fuel type, usually OIL
            if converter.is_dual_fuel():
                pilot_fuel_share = converter.minimum_pilot_fuel.get()
            else:
                pilot_fuel_share = 0.0

            main_capacity = (1.0 - pilot_fuel_share) * fleet_energy
            pilot_capacity = pilot_fuel_share * fleet_energy

            for fuel_type in converter.main_fuel_types:
                capacities[fuel_type][idx] += main_capacity

            for fuel_type in converter.pilot_fuel_types:
                capacities[fuel_type][idx] += pilot_capacity


def _transfer_existing_vessels(fleet: Fleet, idx: int) -> None:
    """
    Transfer the number of vessels of each type to the results.

    Parameters
    ----------
    fleet
        Fleet whose vessel counts are transferred.
    idx
        Current time-step index.
    """
    for v, vessel in enumerate(fleet.vessels):
        fleet.results.existing_vessels[vessel.name][idx] = get_count(fleet, v)


def _transfer_technology_uptake(fleet: Fleet, idx: int) -> None:
    """
    Transfer the newbuild and fleet-average technology uptake to the fleet results.

    Parameters
    ----------
    fleet
        Fleet whose uptake is transferred.
    idx
        Current time-step index.
    """
    results = fleet.results

    for v, vessel in enumerate(fleet.vessels):
        newbuild_mix = fleet.newbuild_technology_mix[v]
        average_mix = calculate_average_mix(fleet, v)

        for i, technology in enumerate(fleet.technologies):
            key = (vessel.name, technology.name)

            results.newbuild_technology_uptake[key][idx] = newbuild_mix[i]
            results.technology_uptake[key][idx] = average_mix[i]


def record_vessel_results(vessel: Vessel, idx: int) -> None:
    """
    Write the vessel's lifetime, lead time, shadow price and booking to its results.

    The booking is that of the bunkering of the fleet as it stands.

    Parameters
    ----------
    vessel
        Vessel whose results are written.
    idx
        Current time-step index.
    """
    results = vessel.results
    expectation = vessel.expectation
    price = _calculate_energy_shadow_price(expectation, idx)

    results.lifetime[idx] = vessel.lifetime.get()
    results.lead_time[idx] = vessel.lead_time.get()
    results.energy_shadow_price[idx] = price

    for key, value in calculate_booking_errors(vessel, idx).items():
        results.booking_error[key][idx] = value

    for key, value in sum_booking_windows(vessel, idx).items():
        results.booking_window[key][idx] = value


def record_booking_cap_prices(vessel: Vessel, idx: int) -> None:
    """
    Write the price of the vessel's booking windows in the expected bunkering.

    The price pairs that bunkering's prices with the windows its rows were booked
    with, which the booking of the existing bunkering replaces: it is written right
    after the expected bunkering, and only where that bunkering held the vessel type
    in the time-step's year, as it prices a type only there.

    Parameters
    ----------
    vessel
        Vessel whose results are written.
    idx
        Current time-step index.
    """
    expectation = vessel.expectation
    if not expectation.in_expected_bunkering[idx]:
        return

    for key, value in _calculate_booking_cap_prices(expectation, idx).items():
        vessel.results.booking_cap_price[key][idx] = value


def _calculate_energy_shadow_price(expectation: VesselExpectation, idx: int) -> float:
    """
    Calculate a vessel's energy shadow price in the expected bunkering of a time step.

    The price averages the energy prices of the vessel's legs and ports, weighted by
    the energy fuel and shore power delivered there. It summarises the prices at
    which the technology installation, and the calibration of the cost of a
    ship-year, value the energy of each leg and port.

    Parameters
    ----------
    expectation
        Expectation of the vessel, holding the expected bunkering's energy prices and
        the energy delivered.
    idx
        Current time-step index.

    Returns
    -------
    float
        Energy shadow price, in currency/GJ, NaN where nothing was delivered.
    """
    prices_sea = expectation.energy_conservation_pi_sea.at[idx]
    prices_port = expectation.energy_conservation_pi_port.at[idx]
    delivered_sea = expectation.energy_delivered_sea.at[idx]
    delivered_port = expectation.energy_delivered_port.at[idx]

    priced_sea = _pair_with_delivered(prices_sea, delivered_sea)
    priced_port = _pair_with_delivered(prices_port, delivered_port)

    return _average_price(chain(priced_sea, priced_port))


def _calculate_booking_cap_prices(
    expectation: VesselExpectation, idx: int
) -> dict[EnergyDemandID, float]:
    """
    Calculate the price of a vessel's booking windows per energy demand type.

    A window caps what its row may burn above its need, and a row burning up to it
    has a negative energy price. The cap's price is the negated price where it is
    negative, averaged over the legs and ports by the window.

    Parameters
    ----------
    expectation
        Expectation of the vessel, holding the expected bunkering's energy prices and
        the windows its rows were booked with.
    idx
        Current time-step index.

    Returns
    -------
    dict[EnergyDemandID, float]
        Cap price per energy demand type, in currency/GJ, NaN where its windows sum
        to zero.
    """
    prices_sea = expectation.energy_conservation_pi_sea.at[idx]
    prices_port = expectation.energy_conservation_pi_port.at[idx]
    windows_sea = expectation.energy_window_sea.at[idx]
    windows_port = expectation.energy_window_port.at[idx]

    cap_prices: dict[EnergyDemandID, float] = {}

    for key in prices_sea:
        prices = chain(prices_sea[key], prices_port.get(key, ()))
        windows = chain(windows_sea[key], windows_port.get(key, ()))
        pairs = zip(prices, windows, strict=True)

        cap_prices[key] = _average_price(
            (max(0.0, -price), window) for price, window in pairs
        )

    return cap_prices


def _pair_with_delivered(
    prices: Mapping[EnergyDemandID, Sequence[float]],
    delivered: Mapping[EnergyDemandID, Sequence[float]],
) -> Iterator[tuple[float, float]]:
    """Pair the price of each energy demand type and leg or port with its delivery."""
    for energy_id, leg_prices in prices.items():
        yield from zip(leg_prices, delivered[energy_id], strict=True)


def _average_price(priced_energies: Iterable[tuple[float, float]]) -> float:
    """
    Average the prices of the energy delivered, weighted by the energy.

    Parameters
    ----------
    priced_energies
        Price, in currency/GJ, and energy delivered, in GJ/year, of each leg and port.

    Returns
    -------
    float
        Energy-weighted average price, in currency/GJ, NaN where no energy was
        delivered.
    """
    weighted_sum = 0.0
    total_energy = 0.0

    for price, energy in priced_energies:
        weighted_sum += price * energy
        total_energy += energy

    if total_energy == 0.0:
        return np.nan

    return weighted_sum / total_energy
