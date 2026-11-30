# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""The fleet and vessel results written at each time step."""

from __future__ import annotations

from itertools import chain
from typing import TYPE_CHECKING

import numpy as np

from navigate.core.enum_ import FuelTypeID
from navigate.simulation.fleet._composition import get_count
from navigate.simulation.fleet._package import get_technologies_by_capex
from navigate.simulation.fleet.power import get_total_power_capacity
from navigate.util import average_yearly_flow, divide_nonzero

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
    Transfer the fleet's fuel-type capacity totals to the output results.

    Parameters
    ----------
    fleet
        Fleet whose fuel-type capacity is transferred.
    idx
        Current time-step index.
    """
    for fuel_type in FuelTypeID:
        capacity = fleet.expectation.fuel_type_capacity[fuel_type]
        fleet.results.fuel_type_capacity[fuel_type][idx] += capacity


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
    technologies = get_technologies_by_capex(fleet.technology_packages)

    for v, vessel in enumerate(fleet.vessels):
        increments = fleet.increments[v]
        newbuild_package_uptake = fleet.newbuild_package_uptake[v]
        total_count = get_count(fleet, v)

        for i, technology in enumerate(technologies):
            # package i + 1 is the first to hold technology i, as the packages are
            # cumulative, so the technology's uptake is that of every package from it
            key = (vessel.name, technology.name)
            adopting = np.s_[i + 1 :]
            newbuild_uptake = np.sum(newbuild_package_uptake[adopting])

            total = 0.0
            for increment in increments:
                adopting_share = np.sum(increment.package_uptake[adopting])
                total += increment.count * adopting_share

            average = float(divide_nonzero(total, total_count))

            results.newbuild_technology_uptake[key][idx] = newbuild_uptake
            results.technology_uptake[key][idx] = average


def record_vessel_results(vessel: Vessel, idx: int) -> None:
    """
    Write the vessel's lifetime, lead time and energy shadow price to its results.

    Parameters
    ----------
    vessel
        Vessel whose results are written.
    idx
        Current time-step index.
    """
    results = vessel.results
    price = _calculate_energy_shadow_price(vessel.expectation, idx)

    results.lifetime[idx] = vessel.lifetime.get()
    results.lead_time[idx] = vessel.lead_time.get()
    results.energy_shadow_price[idx] = price


def _calculate_energy_shadow_price(expectation: VesselExpectation, idx: int) -> float:
    """
    Calculate a vessel's energy shadow price in the expected bunkering of a time step.

    The price averages the energy prices of the vessel's legs and ports, weighted by
    their energy demands. It summarises the prices at which the technology and speed
    decisions value the energy of each leg and port.

    Parameters
    ----------
    expectation
        Expectation of the vessel, holding the expected bunkering's energy prices and
        demands.
    idx
        Current time-step index.

    Returns
    -------
    float
        Energy shadow price, in currency/GJ, NaN where the vessel has no demand.
    """
    prices_sea = expectation.energy_conservation_pi_sea.at[idx]
    prices_port = expectation.energy_conservation_pi_port.at[idx]
    demands_sea = expectation.energy_conservation_rhs_sea.at[idx]
    demands_port = expectation.energy_conservation_rhs_port.at[idx]

    priced_sea = _pair_with_demands(prices_sea, demands_sea)
    priced_port = _pair_with_demands(prices_port, demands_port)

    return _average_price(chain(priced_sea, priced_port))


def _pair_with_demands(
    prices: Mapping[EnergyDemandID, Sequence[float]],
    demands: Mapping[EnergyDemandID, Sequence[float]],
) -> Iterator[tuple[float, float]]:
    """Pair the price of each energy demand type and leg or port with its demand."""
    for energy_id, leg_prices in prices.items():
        yield from zip(leg_prices, demands[energy_id], strict=True)


def _average_price(priced_demands: Iterable[tuple[float, float]]) -> float:
    """
    Average the prices of the energy demands, weighted by the demands.

    Parameters
    ----------
    priced_demands
        Price, in currency/GJ, and demand, in GJ/year, of each leg and port.

    Returns
    -------
    float
        Demand-weighted average price, in currency/GJ, NaN where there is no demand.
    """
    weighted_sum = 0.0
    total_demand = 0.0

    for price, demand in priced_demands:
        weighted_sum += price * demand
        total_demand += demand

    if total_demand == 0.0:
        return np.nan

    return weighted_sum / total_demand
