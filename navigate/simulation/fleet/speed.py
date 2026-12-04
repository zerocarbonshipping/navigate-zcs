# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Speed management: each vessel's cost-optimal mean speed."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np
from scipy.optimize import minimize_scalar

from navigate.simulation.fleet._marginal_saving import calculate_marginal_speed_saving
from navigate.simulation.fleet._residual_energy import (
    calculate_energy_savings,
    calculate_net_energy,
)
from navigate.simulation.fleet.charter import calculate_fuel_and_policy_expenses
from navigate.simulation.fleet.operation import (
    calculate_operations,
    transfer_operations,
)
from navigate.simulation.fleet.power import loads_are_convex
from navigate.simulation.fleet.speed_bins import (
    SpeedRange,
    derive_speed_range,
    mean_to_speeds,
)

if TYPE_CHECKING:
    from navigate.core.nodes.fleet import Fleet
    from navigate.core.nodes.vessel import Vessel

logger = logging.getLogger(__name__)


@dataclass
class _SpeedResult:
    """
    One vessel's optimized speed, before the time-step's speed change limits it.

    Parameters
    ----------
    vessel
        Vessel whose speed is optimized.
    speed_range
        Speeds the vessel can sail at in this time-step.
    mu_optimal
        Optimal mean speed, in knots.
    """

    vessel: Vessel
    speed_range: SpeedRange
    mu_optimal: float


def perform_speed_management(fleet: Fleet, time_step: float, idx: int) -> None:
    """
    Dynamically update each vessel's speed in the fleet if speed management is allowed.

    Each vessel's mean speed moves towards its own optimum, by no more than the
    fleet's maximum speed change over the time-step.

    Parameters
    ----------
    fleet
        Fleet for which speed management is performed.
    time_step
        Current time-step size, in years.
    idx
        Current time-step index.
    """
    if not fleet.allow_speed_management:
        return

    results = [_optimize_vessel_speed(vessel, idx) for vessel in fleet.vessels]

    if fleet.route_speed_optimal:
        for result in results:
            result.mu_optimal = _anchor_speed(result)

    maximum_change = fleet.maximum_speed_change.get() * time_step

    for result in results:
        _finalize_vessel_speed(result, maximum_change, idx)


def _optimize_vessel_speed(vessel: Vessel, idx: int) -> _SpeedResult:
    """
    Calculate a vessel's individually optimal mean speed.

    The optimum minimizes the freight cost per cargo-mile, on the assumption that the
    trade lost to a lower speed is made up by chartering more vessels, so it is the
    optimum across the fleet rather than for one vessel.

    Parameters
    ----------
    vessel
        Vessel whose optimal speed is calculated.
    idx
        Current time-step index.

    Returns
    -------
    _SpeedResult
        Intermediate optimization result.
    """
    speed_range = derive_speed_range(vessel, idx)
    trip = speed_range.trip
    legs = trip.condition_legs
    expectation = vessel.expectation

    # each vessel chartered in for a lower speed costs its asset charter and the
    # fleet-average carried technology charge, as in the cargo charter
    fuel_ref = calculate_fuel_and_policy_expenses(vessel, idx)
    charter_rate: float = (
        expectation.asset_charter_rate[idx] + expectation.technology_charter_rate[idx]
    )

    energy_sea_ref = expectation.energy_sea_condition.at[idx]
    energy_port_ref = expectation.energy_port.at[idx]
    raw_energy_sea = expectation.raw_energy_sea_condition.at[idx]
    raw_energy_port = expectation.raw_energy_port.at[idx]

    # a load without raw energy at the current speed takes the operational savings
    # alone, those the residual energy was built with
    fractions_sea = expectation.operational_saving_fraction_sea
    fractions_port = expectation.operational_saving_fraction_port

    # the saving of the residual energy the expected bunkering ran with against the
    # raw energy carries both the operational savings and the current technology
    # uptake, so a candidate speed's raw energy takes them as the expected bunkering
    # did; the proportional savings are an approximation, since external power has a
    # larger share at lower speeds
    savings_sea = calculate_energy_savings(
        energy_sea_ref, raw_energy_sea, fractions_sea
    )
    savings_port = calculate_energy_savings(
        energy_port_ref, raw_energy_port, fractions_port
    )

    def objective(mu: float) -> float:
        speeds = mean_to_speeds(mu, speed_range)
        operations = calculate_operations(vessel, trip, speeds)

        net_sea = calculate_net_energy(operations.energy_sea, savings_sea)
        net_port = calculate_net_energy(operations.energy_port, savings_port)

        saving = calculate_marginal_speed_saving(vessel, legs, net_sea, net_port, idx)

        return (fuel_ref - saving + charter_rate) / operations.cargo_miles

    # the absolute tolerance lies below scipy's relative one, about 1.5e-8 * mu, so the
    # search narrows the optimum about as far as rounding of the objective allows:
    # where it stops within a wider bracket depends on the path of its trial points,
    # which a last-bit difference in an input can change
    bounds = (speed_range.mu_low, speed_range.mu_high)
    solution = minimize_scalar(
        objective, bounds=bounds, method="bounded", options={"xatol": 1e-9}
    )

    # minimize_scalar works best on a unimodal objective, which convex load
    # functions make likely
    if not loads_are_convex(vessel):
        logger.warning(
            "%s: Does not have convex load functions which may lead to suboptimal "
            "speed management results.",
            vessel,
        )

    return _SpeedResult(vessel, speed_range, float(solution.x))


def _anchor_speed(result: _SpeedResult) -> float:
    """
    Anchor a vessel's optimal mean speed to the mean of its route's reference speeds.

    The route's reference speeds are assumed optimal when the anchors are first stored,
    so the modelled optimum only moves the speed by how far it has shifted since then:
    the anchored speed is anchor_ref + (mu_optimal - anchor_opt). The first call stores
    the route's mean speed and the current optimum as the anchors, so it returns the
    route's mean speed.

    Parameters
    ----------
    result
        Intermediate optimization result of the vessel.

    Returns
    -------
    float
        Anchored optimal mean speed, in knots.
    """
    expectation = result.vessel.expectation

    if np.isnan(expectation.speed_anchor_reference):
        expectation.speed_anchor_reference = result.speed_range.mu_route
        expectation.speed_anchor_optimal = result.mu_optimal

    anchor_ref = expectation.speed_anchor_reference
    anchor_opt = expectation.speed_anchor_optimal

    return anchor_ref + (result.mu_optimal - anchor_opt)


def _finalize_vessel_speed(
    result: _SpeedResult, maximum_change: float, idx: int
) -> None:
    """
    Move a vessel's mean speed towards its optimum, transfer its results, store results.

    Parameters
    ----------
    result
        Intermediate optimization result of the vessel.
    maximum_change
        Largest change of the mean speed in this time-step, up or down, in knots.
    idx
        Current time-step index.
    """
    vessel = result.vessel
    speed_range = result.speed_range
    trip = speed_range.trip
    sailed = trip.sailed
    distribution = speed_range.distribution

    mu_ref = speed_range.mu_ref
    mu_optimal = result.mu_optimal

    change = float(np.clip(mu_optimal - mu_ref, -maximum_change, maximum_change))
    mu_actual = mu_ref + change

    speeds_actual = mean_to_speeds(mu_actual, speed_range)
    speeds_optimal = mean_to_speeds(mu_optimal, speed_range)

    operations_actual = calculate_operations(vessel, trip, speeds_actual)
    transfer_operations(vessel, trip, operations_actual, idx)
    vessel.expectation.speed_mean = mu_actual

    results = vessel.results
    results.minimum_speed[idx] = np.min(speed_range.speeds_min[sailed])
    results.maximum_speed[idx] = np.max(speed_range.speeds_max[sailed])
    results.actual_speed[idx] = np.average(speeds_actual, weights=distribution)
    results.optimal_speed[idx] = np.average(speeds_optimal, weights=distribution)
    results.lowest_speed[idx] = np.min(speeds_actual[sailed])
    results.highest_speed[idx] = np.max(speeds_actual[sailed])
