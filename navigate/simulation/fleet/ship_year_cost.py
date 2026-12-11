# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

r"""
The cost of a ship-year: what the bunkering LP charges for each ship-year work takes.

A speed bin slower than the operating point takes more ship-years for the same work,
and a faster one fewer (``_speed_mix``). Each costs K = H + F, the charter H of one
more vessel of the type (``calculate_ship_charter``) plus an offset F. F is zero
unless the fleet takes the route's speed as optimal: then F is calibrated once per
vessel type, at the first time-step the expected bunkering of the time-step's own
year holds it and its calibration table has a bin beside the operating point, so
that its route's speed is optimal at that bunkering's prices
(``calibrate_ship_year_costs``), and held for the rest of the run. Until then, the
type awaits its calibration (``awaits_calibration``) and sails its route's speed.

The calibration takes the bins k of the calibration table (``build_calibration_bins``),
indexed from 0, the operating point among them with o_k its share of the year at bin
k. With c_k what a ship-year at bin k costs at the prices of the expected bunkering of
the time-step, its energy and charter, net of the allowance its work earns under the
regulations (``_price_bins``), c_op = \sum_k o_k c_k the operating point's, and t_k
the ship-years bin k takes for a ship-year of the operating point's work, the
bunkering keeps that work at the operating point rather than moving it to bin k while

    t_k (c_k + F) >= c_op + F

which bounds F by

    (t_k c_k - c_op) / (1 - t_k)

from above for a faster bin, t_k < 1, and from below for a slower one, t_k > 1.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

import numpy as np

from navigate.core.enum_ import BunkerScopeID
from navigate.simulation.fleet._speed_mix import calculate_ship_years_per_work
from navigate.simulation.fleet.shore_power import calculate_shore_power_limit
from navigate.simulation.fleet.speed_bins import (
    build_calibration_bins,
    calculate_reaches,
)
from navigate.simulation.fleet.technology_effect import (
    calculate_retrofit_ratios,
    derive_fleet_technology,
)
from navigate.util import drop_negligible

if TYPE_CHECKING:
    from collections.abc import Mapping

    from navigate.core.expectations.speed_bins import SpeedBins
    from navigate.core.nodes.fleet import Fleet
    from navigate.core.nodes.vessel import Vessel
    from navigate.simulation.fleet.speed_range import SpeedRange
    from navigate.util.types_ import FloatArray

logger = logging.getLogger(__name__)


def update_ship_year_costs(fleets: dict[str, Fleet], idx: int) -> None:
    """
    Update the cost of a ship-year of every vessel type with speed bins.

    The cost holds from the time-step on, as neither the charter nor the offset is
    forecast.

    Parameters
    ----------
    fleets
        All fleets in the simulation.
    idx
        Current time-step index.
    """
    for fleet in fleets.values():
        for vessel in fleet.vessels:
            expectation = vessel.expectation

            if expectation.speed_bins is None:
                continue

            charter = calculate_ship_charter(vessel, idx)

            if fleet.route_speed_optimal:
                cost = charter + expectation.ship_year_cost_offset
            else:
                cost = charter

            expectation.ship_year_cost[idx:] = cost


def calculate_ship_charter(vessel: Vessel, idx: int) -> float:
    """
    Calculate what one more vessel of a type costs a year to charter.

    A vessel chartered in to carry the work a lower speed leaves undone costs its
    asset charter and the fleet-average carried technology charge, as in the cargo
    charter. Before the time-step's technology installation, the charge is the one
    the previous time-step left (``transfer_technology_charter_rate``).

    Parameters
    ----------
    vessel
        Vessel type chartered in.
    idx
        Current time-step index.

    Returns
    -------
    float
        Charter of a ship-year, H, in currency/year.
    """
    expectation = vessel.expectation
    asset_rate = expectation.asset_charter_rate[idx]
    technology_rate = expectation.technology_charter_rate[idx]

    charter: float = asset_rate + technology_rate
    return charter


def awaits_calibration(fleet: Fleet, vessel: Vessel) -> bool:
    """
    Check whether a vessel type's cost of a ship-year awaits its calibration.

    Parameters
    ----------
    fleet
        Fleet of the vessel type.
    vessel
        Vessel type checked.

    Returns
    -------
    bool
        Whether the fleet takes the route's speed as optimal and the vessel type's
        offset is not yet calibrated.
    """
    offset = vessel.expectation.ship_year_cost_offset
    return fleet.route_speed_optimal and bool(np.isnan(offset))


def calibrate_ship_year_costs(
    fleets: dict[str, Fleet],
    speed_ranges: Mapping[str, SpeedRange],
    timeline: FloatArray,
    idx: int,
) -> None:
    """
    Calibrate the offset of each vessel type held that awaits its calibration.

    A vessel type is held where the expected bunkering of the time-step's own year
    holds it. It sails its route's speed at this time-step, as neither bunkering
    offered it bins, and its offset is calibrated at the bins next to that speed,
    at the technology the bunkering ran with. Where no bin lies beside that speed,
    as where no speed change is allowed, the type keeps awaiting its calibration:
    it is offered no bins, which leaves it the route's speed it could only sail
    anyway, and is calibrated at the first time-step that has such a bin.

    Parameters
    ----------
    fleets
        All fleets in the simulation.
    speed_ranges
        Speed range of each vessel at the time-step, by its name.
    timeline
        Simulation timeline, in years.
    idx
        Current time-step index.
    """
    ratios = calculate_retrofit_ratios(fleets, idx)

    for fleet in fleets.values():
        if not fleet.allow_speed_management:
            continue

        technology = derive_fleet_technology(fleet, ratios)
        reach = calculate_reaches(fleet, timeline, idx)[0]
        counts = fleet.expectation.count

        for vessel, increments in zip(fleet.vessels, fleet.increments, strict=True):
            is_held = counts[vessel.name, BunkerScopeID.EXPECTED][idx] > 0.0

            if not is_held or not awaits_calibration(fleet, vessel):
                continue

            speed_range = speed_ranges[vessel.name]
            bins = build_calibration_bins(
                vessel,
                technology,
                increments,
                speed_range,
                reach,
                fleet.speed_bins,
                idx,
            )
            offset = _calibrate_offset(vessel, bins, idx)

            if offset is not None:
                vessel.expectation.ship_year_cost_offset = offset


def _calibrate_offset(vessel: Vessel, bins: SpeedBins, idx: int) -> float | None:
    """
    Calibrate the offset F at which the operating point's speed is optimal.

    F is the midpoint of the bounds the bins next to the operating point set (module
    docstring): the route's speed is then optimal at these prices, with equal slack
    in the cost of a ship-year to either side. A load table is linear between its
    speeds, so where both bins lie between the same two the bounds are equal and
    there is no slack: every speed between those two then costs the same, and the
    speed moves to one of them once a price or the charter changes. Where the bounds
    cross, as loads that are not convex make them, no F makes the route's speed
    optimal; the midpoint is taken and a warning logged.

    Where the operating point is at a technical limit, only the bin on the other
    side bounds F, and F is zero held to that bound: the speed cannot move past the
    limit, so it takes no offset beyond what keeps it from moving away. Without a
    bin to either side, as where no speed change is allowed, nothing bounds F, and
    it is not calibrated.

    Parameters
    ----------
    vessel
        Vessel type calibrated.
    bins
        Its calibration bins, the operating point one of them.
    idx
        Current time-step index.

    Returns
    -------
    float | None
        Offset F, in currency/year; None where no bin bounds it.
    """
    t = calculate_ship_years_per_work(bins)
    saved = 1.0 - t

    faster = saved > 0.0
    slower = saved < 0.0

    if not (faster.any() or slower.any()):
        return None

    c, c_gross = _price_bins(vessel, bins, idx)
    c_op = c @ bins.operating_shares
    excess = t * c - c_op

    upper = float(np.min(excess[faster] / saved[faster], initial=np.inf))
    lower = float(np.max(excess[slower] / saved[slower], initial=-np.inf))

    if not (np.isfinite(lower) and np.isfinite(upper)):
        return float(np.clip(0.0, lower, upper))

    # the bounds are computed from costs of a ship-year, so a crossing within
    # rounding of those is no crossing; the allowance a ship-year earns can offset
    # most of its cost, so the rounding is that of the costs before the offset
    if drop_negligible(lower - upper, c_gross @ bins.operating_shares) > 0.0:
        logger.warning(
            "%s: No cost of a ship-year makes the route's speed optimal, as the "
            "loads are not convex there: a slower speed bounds its offset from "
            "below at %.6g and a faster one from above at %.6g. The midpoint is "
            "taken.",
            vessel,
            lower,
            upper,
        )

    return (lower + upper) / 2.0


def _price_bins(
    vessel: Vessel, bins: SpeedBins, idx: int
) -> tuple[FloatArray, FloatArray]:
    """
    Price a ship-year at each bin at the prices of the expected bunkering.

    The prices are those of the expected bunkering of the time-step's own year
    (``transfer_dual_solution`` in navigate.simulation.bunker): of the energy each
    leg and port needs, charged on the energy booked there as the LP charges a bin,
    of the shore-power limit in each port and of the allowance an actual and a
    nominal cargo-mile on each leg earns under the regulations, the prices of the
    limit and of the allowance zero or negative. The charter of a ship-year
    (``calculate_ship_charter``) is added last.

    Parameters
    ----------
    vessel
        Vessel type priced.
    bins
        Its bins.
    idx
        Current time-step index.

    Returns
    -------
    tuple[FloatArray, FloatArray]
        What a ship-year at each bin costs, c_k: its energy and charter, net of the
        allowance its work earns under the regulations, in currency/year; then the
        same with the allowance's value counted as a cost, the magnitude c_k is
        computed from.
    """
    expectation = vessel.expectation

    prices_sea = expectation.energy_conservation_pi_sea.at[idx]
    prices_port = expectation.energy_conservation_pi_port.at[idx]
    prices_limit = np.asarray(expectation.shore_power_limit_pi_port.at[idx])
    prices_allowance = np.asarray(expectation.allowance_pi_leg.at[idx])
    prices_allowance_nominal = np.asarray(expectation.allowance_pi_leg_nominal.at[idx])

    potential = bins.shore_power_potential_port
    limits = np.asarray(calculate_shore_power_limit(vessel, potential, idx))

    energy = prices_limit @ limits

    for key, prices in prices_sea.items():
        energy = energy + np.asarray(prices) @ bins.booked_energy_sea_leg[key]

    for key, prices in prices_port.items():
        energy = energy + np.asarray(prices) @ bins.booked_energy_port[key]

    credit = prices_allowance @ bins.cargo_miles_leg
    credit = credit + prices_allowance_nominal @ bins.cargo_miles_leg_nominal

    charter = calculate_ship_charter(vessel, idx)

    costs = energy + credit + charter
    costs_gross = energy + np.abs(credit) + charter

    return costs, costs_gross
