# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

r"""
The energy the fleet books for each vessel type on its rows of the bunkering LP.

The bunkering LP holds, for each vessel type in each year, a row per energy demand
type and leg or port call on which fuel and shore power deliver the energy of one
vessel (``energy_conservation`` in navigate.simulation.bunker). The fleet books the
rows at the vessel type's last plan, taken from the latest expected bunkering
(``record_last_plans``): the mix groups p that bunkering was built with, each the
vessels whose cohorts carry one technology mix, a share w^{lag}_p of the type's
vessels, and the operation \zeta^{lag} it chose for each year, the share of the year
a ship sails at each speed bin.

The LP books E^{lag}, the energy of the plan's mean vessel by the energy function as
it stands (``calculate_group_energy``): Q^{lag}_{op} at its operating point and
Q^{lag}_k at bin k, where the residual energy of the type is Q_{op} and Q_k. Today a
share w_p of the type's vessels is in group p, whose vessels burn E_p. A row of a
year credits each group what it saves beyond the plan's mean vessel at the plan's
operation of the year, and books

    C_p       = E^{lag}(\zeta^{lag}) - E_p(\zeta^{lag})
    window    = \sum_p w_p max(0, C_p)
    shortfall = \sum_p w_p max(0, -C_p)
    credit    = window - shortfall

    need <= delivered <= need + window,    need = Q^{lag}_{op} - credit

with the energy of an operation the bins' energies weighted bin by bin,
E(\zeta) = \sum_k \zeta_k E_k. The work the LP moves to a bin books that bin's
Q^{lag}_k (``_moved_work`` in navigate.simulation.bunker), so at the ship-years z the
work takes at each bin the row needs E^{lag}(z) - credit, and this exceeds the
residual energy \sum_p w_p E_p(z) by

    \sum_p (w_p - w^{lag}_p) (\Delta_p(z) - \Delta_p(\zeta^{lag}))

with \Delta_p = E_q - E_p for any group q, a group absent from either side at a share
of zero there: the change in each group's share times the change in its saving away
from the plan's operation. The booking is exact at that operation and wherever the
shares are unchanged. The row admits up to E^{lag}(z) + shortfall, never below
zero, so a need below zero admits a delivery of none; the credit is the window less
the shortfall of one set of C_p, each snapped as ``subtract`` snaps a difference, so
that this holds in floating point too.

A row's need is the vessel type's residual energy, to the bit, where the booking
would be exact by rule:

- for the type's groups, where its energy is not booked at the plan's mean vessel
  (``is_booked_at_plan``): where it has no last plan, and where its mix groups are
  the plan's;
- in a year the LP offers the type no bin to move its work to
  (``SpeedBins.takes_moved_work``), whose operation is then the LP's own.

The window there follows the arithmetic above at the plan's groups, or the type's
own where it has no plan, and at the plan's operation of the year, or the LP's
operating point where the plan's is not the year's. A fleet that approximates its
technology books no window, as no group sets its energy.

At the solution, the LP moved a share m_k of the work of a ship-year at the
operating point to bin k, where it takes t_k ship-years (``_speed_mix``). The energy
a row booked then exceeds the residual energy by

    (need_{op} - Q_{op}) + \sum_k m_k t_k (Q^{lag}_k - Q_k)
                         - \sum_k m_k (Q^{lag}_{op} - Q_{op})

an exact zero where the booking is exact by rule (``calculate_booking_errors``). A
group books its own energy below zero where it saves more beyond the plan's mean
vessel than that vessel burns at the solution, and a row books below zero where its
need there does (``warn_negative_bookings``).
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, NamedTuple

import numpy as np

from navigate.core.enum_ import PORT_ENERGY_DEMANDS, BunkerScopeID, EnergyDemandID
from navigate.core.expectations.last_plan import LastPlan
from navigate.simulation.fleet._composition import get_counts, is_in_service
from navigate.simulation.fleet._residual_energy import calculate_mix_energies
from navigate.simulation.fleet._speed_mix import (
    calculate_ship_years_per_work,
    calculate_speed_mix,
    stack_bins,
    stack_per_key,
)
from navigate.simulation.fleet._technology_mix import (
    build_technology_effects,
    count_vessels_per_mix,
)
from navigate.simulation.fleet.operation import calculate_operations
from navigate.simulation.fleet.technology_effect import (
    approximates_technology,
    calculate_group_energy,
    calculate_operational_energy,
    is_booked_at_plan,
)
from navigate.util import drop_negligible, is_negligible, subtract, sum_per_key

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from navigate.core.expectations.speed_bins import SpeedBins
    from navigate.core.increment import VesselIncrement
    from navigate.core.nodes.fleet import Fleet
    from navigate.core.nodes.vessel import Vessel
    from navigate.simulation.fleet._residual_energy import MixEnergies
    from navigate.simulation.fleet._technology_mix import TechnologyEffects
    from navigate.simulation.fleet.speed_range import SpeedLimits
    from navigate.util.types_ import BoolArray, FloatArray, FloatLike

logger = logging.getLogger(__name__)


class _Booking(NamedTuple):
    """
    The booking of a vessel type's energy rows over the years of a bunkering LP.

    The need and the window bound what each row delivers. The largest own credit, the
    most a mix group saves beyond the plan's mean vessel, is what a group's own
    booking is read against at the solution (``_find_negative_rows``). Each value is
    per energy row, the sea rows first (``_stack_rows``), and year, in GJ/year.
    """

    need: FloatArray
    window: FloatArray
    largest_own_credit: FloatArray


class _NegativeBooking(NamedTuple):
    """
    The energy rows of a vessel type and energy demand type booked below zero.

    The rows are those of every year of a bunkering LP, a row of each year counted
    on its own, and the years are named by their dates, those of the first and the
    last year with a row below zero. The bookings are those at the LP's solution, in
    GJ/year: a group's own, the energy of the plan's mean vessel less its largest own
    credit, and the row's need, the smallest of each over the years.
    """

    vessel: str
    demand_type: EnergyDemandID
    first_year: str
    last_year: str
    rows: int
    smallest_own_booking: float
    smallest_need: float


class _Solution(NamedTuple):
    """
    A vessel type's energy rows of a year at the solution of a bunkering LP.

    The quantities of the module docstring's booking error: per row
    (``_stack_rows``), and per row and bin for Q_k and Q^{lag}_k, in GJ/year; the
    shares m and ship-years t per bin. A vessel type without bins has none.
    """

    need_op: FloatArray
    q_op: FloatArray
    q_lag_op: FloatArray
    q_k: FloatArray
    q_lag_k: FloatArray
    m: FloatArray
    t: FloatArray


class _Operations(NamedTuple):
    """
    A vessel's operational energy and times at a stack of operations.

    The operations are on the last axis of every value.
    """

    sea: dict[EnergyDemandID, FloatArray]
    port: dict[EnergyDemandID, FloatArray]
    times_sea: FloatArray
    times_port: FloatArray


def record_last_plans(fleets: dict[str, Fleet], timeline: FloatArray, idx: int) -> None:
    """
    Record each vessel type's last plan, from the expected bunkering just solved.

    A vessel type's plan is the mix groups the bunkering was built with, which the
    time-step's technology installation and fleet evolution have yet to change, and
    the bins it moved the work of each year to. A type gets none where the bunkering
    held no vessel of it in service: where it is not in service, where the bunkering
    held it in no year, and where its fleet approximates its technology, whose energy
    no group sets.

    Parameters
    ----------
    fleets
        All fleets in the simulation.
    timeline
        Simulation timeline, in years.
    idx
        Current time-step index.
    """
    for fleet in fleets.values():
        approximates = approximates_technology(fleet)
        in_service = is_in_service(np.array(get_counts(fleet)))
        counts = fleet.expectation.count

        for v, vessel in enumerate(fleet.vessels):
            increments = fleet.increments[v]
            held = counts[vessel.name, BunkerScopeID.EXPECTED][idx:] > 0.0

            if approximates or not (in_service[v] and held.any()):
                vessel.expectation.last_plan = None
            else:
                plan = _build_last_plan(vessel, increments, held, timeline, idx)
                vessel.expectation.last_plan = plan


def book_energy(
    fleets: dict[str, Fleet], speed_limits: Mapping[str, SpeedLimits], steps: range
) -> None:
    """
    Book every vessel type's energy rows for a bunkering LP (module docstring).

    Parameters
    ----------
    fleets
        All fleets in the simulation.
    speed_limits
        Speed limits of each vessel at the time-step, by its name.
    steps
        Time-steps of the years the LP holds, the current one first.
    """
    for fleet in fleets.values():
        approximates = approximates_technology(fleet)
        effects = build_technology_effects(fleet.technologies)

        for vessel, increments in zip(fleet.vessels, fleet.increments, strict=True):
            if approximates:
                booking = _calculate_exact_booking(vessel, steps)
            else:
                limits = speed_limits[vessel.name]
                booking = _calculate_booking(
                    fleet, vessel, increments, effects, limits, steps
                )

            _transfer_booking(vessel, booking, steps)


def calculate_booking_errors(vessel: Vessel, idx: int) -> dict[EnergyDemandID, float]:
    """
    Calculate the energy a vessel type booked beyond its residual energy.

    The energy is that at the solution of the latest bunkering LP of the time-step,
    in the form of the module docstring.

    Parameters
    ----------
    vessel
        Vessel type booked.
    idx
        Current time-step index.

    Returns
    -------
    dict[EnergyDemandID, float]
        Booking error per energy demand type, summed over its legs and port calls, in
        GJ/year.
    """
    need_op, q_op, q_lag_op, q_k, q_lag_k, m, t = _get_solution(vessel, idx)

    errors = (
        (need_op - q_op) + (q_lag_k - q_k) @ (m * t) - (q_lag_op - q_op) * np.sum(m)
    )

    # a row booked exactly at the solution leaves a remainder of these sums, dropped
    # against the row's energy at the operating point; a row exact by rule books
    # the residual energy itself, so that every term is an exact zero already
    errors = drop_negligible(errors, np.maximum(np.abs(need_op), np.abs(q_op)))
    legs = len(vessel.route.get_legs())

    return sum_per_key(_join_rows(errors, legs))


def sum_booking_windows(vessel: Vessel, idx: int) -> dict[EnergyDemandID, float]:
    """
    Sum the windows a vessel type's energy rows were booked with in a year.

    Parameters
    ----------
    vessel
        Vessel type booked.
    idx
        Current time-step index, the year summed.

    Returns
    -------
    dict[EnergyDemandID, float]
        Window per energy demand type, summed over its legs and port calls, in
        GJ/year.
    """
    expectation = vessel.expectation

    window_sea = expectation.energy_window_sea.at[idx]
    window_port = expectation.energy_window_port.at[idx]

    return sum_per_key(_join_per_demand(window_sea, window_port))


def warn_negative_bookings(
    fleets: dict[str, Fleet],
    dates: Mapping[int, str],
    scope: BunkerScopeID,
    date: str,
) -> None:
    """
    Warn of the energy rows a bunkering LP booked below zero at its solution.

    One warning covers every year the LP holds.

    Parameters
    ----------
    fleets
        All fleets in the simulation.
    dates
        Date of each year the LP holds, as ``2031-01-01``, by the index of its
        time-step.
    scope
        Scope of the bunkering LP.
    date
        Date of the time-step.
    """
    negatives = _find_negative_bookings(fleets, dates, scope)
    if not negatives:
        return

    rows = sum(negative.rows for negative in negatives)
    vessels = len({negative.vessel for negative in negatives})
    table = {
        "Vessel type": [negative.vessel for negative in negatives],
        "Energy demand": [negative.demand_type.name for negative in negatives],
        "First year": [negative.first_year for negative in negatives],
        "Last year": [negative.last_year for negative in negatives],
        "Rows": [negative.rows for negative in negatives],
        "Smallest own booking (GJ/year)": [
            negative.smallest_own_booking for negative in negatives
        ],
        "Smallest need (GJ/year)": [negative.smallest_need for negative in negatives],
    }

    logger.warning(
        "The %s bunkering at %s books %d energy rows of %d vessel types below zero, "
        "in the years the table names, at the operation it chose: a technology mix "
        "group saves more beyond the last expected bunkering's mean vessel than that "
        "vessel burns there. A row whose need falls below zero need deliver nothing: "
        "the credit below zero is lost, though the row may still burn within its "
        "window.",
        scope.name.lower(),
        date,
        rows,
        vessels,
        extra={"table": table},
    )


def _build_last_plan(
    vessel: Vessel,
    increments: Sequence[VesselIncrement],
    held: BoolArray,
    timeline: FloatArray,
    idx: int,
) -> LastPlan:
    """
    Build a vessel type's plan from the expected bunkering just solved.

    The bins kept are those sailed in some year. A vessel type without bins sails its
    operating point every year, as one bin.

    Parameters
    ----------
    vessel
        Vessel type planned.
    increments
        Age cohorts of the vessel type, as the bunkering was built with them.
    held
        Whether the bunkering held the vessel type in each year from the time-step on.
    timeline
        Simulation timeline, in years.
    idx
        Current time-step index.

    Returns
    -------
    LastPlan
        The vessel type's plan.
    """
    expectation = vessel.expectation
    bins = expectation.speed_bins
    mixes, counts = count_vessels_per_mix(increments)

    if bins is None:
        speeds = _as_column(expectation.speeds_condition.at[idx])
        time_shares = np.zeros((timeline.size, 1))
        time_shares[idx:] = 1.0
    else:
        moved_work_shares = expectation.moved_work_shares
        speeds = bins.speeds_condition
        time_shares = _calculate_plan_time_shares(
            bins, moved_work_shares, held, timeline, idx
        )

    sailed = np.any(time_shares > 0.0, axis=0)

    return LastPlan(
        mixes=tuple(mixes),
        counts=tuple(counts),
        speeds_condition=speeds[:, sailed],
        time_shares=time_shares[:, sailed],
    )


def _calculate_plan_time_shares(
    bins: SpeedBins,
    moved_work_shares: Sequence[FloatArray],
    held: BoolArray,
    timeline: FloatArray,
    idx: int,
) -> FloatArray:
    """
    Calculate the share of each year a ship of a vessel type sails at each bin.

    It is the year's mix of the bins (``calculate_speed_mix``), the operating point's
    bin where the bunkering moved no work. A year the bunkering did not hold the type
    takes the shares of the held year nearest it in time, the earlier of two as near.

    Parameters
    ----------
    bins
        Speed bins the bunkering solved with.
    moved_work_shares
        Share of the work the bunkering moved to each bin, per time-step, fraction.
    held
        Whether the bunkering held the vessel type in each year from the time-step on.
    timeline
        Simulation timeline, in years.
    idx
        Current time-step index.

    Returns
    -------
    FloatArray
        Share of each year at each bin, the time-step axis first, zero before the
        time-step, fraction.
    """
    steps_held = idx + np.flatnonzero(held)
    times_held = timeline[steps_held]
    time_shares = np.zeros((timeline.size, bins.operating_shares.size))

    for t in range(idx, timeline.size):
        distances = np.abs(times_held - timeline[t])

        # two dates as near lie a rounding apart in distance where they are not
        # whole years from the timeline's first; argmax takes the earlier of them
        is_nearest = is_negligible(distances - np.min(distances), timeline[-1])
        nearest = steps_held[np.argmax(is_nearest)]

        mix = calculate_speed_mix(bins, moved_work_shares[nearest])
        time_shares[t] = mix.time_shares

    return time_shares


def _calculate_exact_booking(vessel: Vessel, steps: range) -> _Booking:
    """
    Book a vessel type's energy rows as equalities at its residual energy.

    Parameters
    ----------
    vessel
        Vessel type booked.
    steps
        Time-steps of the years booked.

    Returns
    -------
    _Booking
        The residual energy of the operating point as the need, and a window and
        largest own credit of exactly zero.
    """
    q_op, _ = _get_operating_energies(vessel, slice(steps.start, steps.stop))
    return _Booking(q_op, np.zeros_like(q_op), np.zeros_like(q_op))


def _calculate_booking(
    fleet: Fleet,
    vessel: Vessel,
    increments: Sequence[VesselIncrement],
    effects: TechnologyEffects,
    limits: SpeedLimits,
    steps: range,
) -> _Booking:
    """
    Book a vessel type's energy rows at its last plan (module docstring).

    Parameters
    ----------
    fleet
        Fleet of the vessel type.
    vessel
        Vessel type booked.
    increments
        Age cohorts of the vessel type.
    effects
        Effects of the fleet's technologies.
    limits
        Speed limits of the vessel type at the time-step.
    steps
        Time-steps of the years booked, the current one first.

    Returns
    -------
    _Booking
        The need and window of each row in each year.
    """
    plan = vessel.expectation.last_plan
    bins = vessel.expectation.speed_bins
    q_op, q_lag_op = _get_operating_energies(vessel, slice(steps.start, steps.stop))

    mixes, counts = _count_groups(fleet, increments)
    w = np.array(counts) / float(np.sum(counts))

    moves_work = _can_move_work(bins, steps)
    zeta = _calculate_booked_operations(plan, moves_work, steps)
    sailed = np.any(zeta > 0.0, axis=0)

    e_lag_k, e_k = _calculate_operation_energies(
        vessel, effects, limits, mixes, counts, plan, sailed, steps.start
    )

    need = np.empty_like(q_op)
    window = np.empty_like(q_op)
    largest_own_credit = np.empty_like(q_op)

    for j, zeta_j in enumerate(zeta):
        e_lag = e_lag_k @ zeta_j
        e = e_k @ zeta_j
        year = _calculate_year_booking(q_lag_op[:, j], e_lag, e, w)
        need[:, j], window[:, j], largest_own_credit[:, j] = year

    # a year that moves no work sails the LP's operating point, where the booking is
    # exact as it is for a type whose energy is not booked at the plan
    if is_booked_at_plan(plan, increments):
        need = np.where(moves_work, need, q_op)
    else:
        need = q_op

    return _Booking(need, window, largest_own_credit)


def _calculate_year_booking(
    q_lag_op: FloatArray, e_lag: FloatArray, e: FloatArray, w: FloatArray
) -> tuple[FloatArray, FloatArray, FloatArray]:
    """
    Book the need, the window and the largest own credit of a year's energy rows.

    Parameters
    ----------
    q_lag_op
        Energy booked at the LP's operating point, Q^lag_op, per row, in GJ/year.
    e_lag
        Energy of the plan's mean vessel at the year's operation, E^lag(zeta), per
        row, in GJ/year.
    e
        Energy of each group of the vessel type at that operation, E_p(zeta), the
        group axis first, in GJ/year.
    w
        Share of the type's vessels in each group, fraction.

    Returns
    -------
    FloatArray
        Need of each row, in GJ/year.
    FloatArray
        Window of each row, in GJ/year.
    FloatArray
        Largest credit of a group of each row, in GJ/year.
    """
    own_credits = subtract(e_lag, e)

    window = w @ np.maximum(own_credits, 0.0)
    shortfall = w @ np.maximum(-own_credits, 0.0)

    # the window less the shortfall of the same snapped credits, not w @ own_credits:
    # need + window is then the booked energy plus the shortfall in floating point
    # too, never below zero, so that the row's upper end admits a delivery of none
    credit = window - shortfall

    return q_lag_op - credit, window, np.max(own_credits, axis=0)


def _get_operating_energies(
    vessel: Vessel, years: int | slice
) -> tuple[FloatArray, FloatArray]:
    """
    Get a vessel type's residual and booked energy at its operating point.

    Parameters
    ----------
    vessel
        Vessel type read.
    years
        Index of the time-step of the year read, or a slice of them.

    Returns
    -------
    FloatArray
        Residual energy, Q_op, per row, and year where a slice is read, in GJ/year.
    FloatArray
        Booked energy, Q^lag_op, per row, and year where a slice is read, in GJ/year.
    """
    expectation = vessel.expectation

    sea_leg = expectation.energy_sea_leg.at[years]
    port = expectation.energy_port.at[years]
    booked_sea_leg = expectation.booked_energy_sea_leg.at[years]
    booked_port = expectation.booked_energy_port.at[years]

    return _stack_rows(sea_leg, port), _stack_rows(booked_sea_leg, booked_port)


def _count_groups(
    fleet: Fleet, increments: Sequence[VesselIncrement]
) -> tuple[list[FloatArray], list[float]]:
    """
    Count the vessels of a type in each of its mix groups.

    A type without vessels, which an LP may hold at a count of its own, burns its
    operational energy, as one group carrying no technology does.

    Parameters
    ----------
    fleet
        Fleet of the vessel type.
    increments
        Age cohorts of the vessel type.

    Returns
    -------
    list[FloatArray]
        Share of the vessels of each group carrying each technology, fraction.
    list[float]
        Vessels in each group.
    """
    mixes, counts = count_vessels_per_mix(increments)

    if not mixes:
        return [np.zeros(len(fleet.technologies))], [1.0]

    return mixes, counts


def _can_move_work(bins: SpeedBins | None, steps: range) -> BoolArray:
    """
    Check in which years the LP offers a vessel type a bin to move its work to.

    Parameters
    ----------
    bins
        Speed bins the LP is built with; None where it has none.
    steps
        Time-steps of the years booked.

    Returns
    -------
    BoolArray
        Whether each year may move work to a bin (``SpeedBins.takes_moved_work``).
    """
    if bins is None:
        return np.zeros(len(steps), dtype=bool)

    first_steps = bins.first_steps[bins.takes_moved_work]
    return np.array([np.any(first_steps <= t) for t in steps])


def _calculate_booked_operations(
    plan: LastPlan | None, moves_work: BoolArray, steps: range
) -> FloatArray:
    """
    Calculate the operation each year's rows are booked at.

    An operation is the share of the year at each of the operations evaluated
    (``_calculate_operation_energies``): the whole year at the LP's operating point,
    or the plan's shares of its bins in a year that moves work.

    Parameters
    ----------
    plan
        Last plan of the vessel type; None where it has none.
    moves_work
        Whether each year may move work to a bin.
    steps
        Time-steps of the years booked.

    Returns
    -------
    FloatArray
        Share of each year at each operation, the year axis first, fraction.
    """
    if plan is None:
        return np.ones((len(steps), 1))

    bins = plan.time_shares.shape[1]

    planned = np.zeros((len(steps), 1 + bins))
    planned[:, 1:] = plan.time_shares[steps.start : steps.stop]

    operating_point = np.zeros(1 + bins)
    operating_point[0] = 1.0

    return np.where(moves_work[:, np.newaxis], planned, operating_point)


def _calculate_operation_energies(
    vessel: Vessel,
    effects: TechnologyEffects,
    limits: SpeedLimits,
    mixes: Sequence[FloatArray],
    counts: Sequence[float],
    plan: LastPlan | None,
    sailed: BoolArray,
    idx: int,
) -> tuple[FloatArray, FloatArray]:
    """
    Calculate the energies of a vessel type's rows at the operations booked.

    The operations are the LP's operating point, first, and the bins of the type's
    last plan. Only those some year booked sails are evaluated; the energy of any
    other is left at zero, as its share is zero in every year, so that weighting the
    operations by the year's shares gives the same sum to the bit. The mean vessel is
    the plan's, or the type's own where it has no plan. The mixes of the plan's
    groups and of the type's own are evaluated together, as they mostly carry the
    same states.

    Parameters
    ----------
    vessel
        Vessel type booked.
    effects
        Effects of the fleet's technologies.
    limits
        Speed limits of the vessel type at the time-step.
    mixes
        Share of the vessels of each group of the type carrying each technology,
        fraction.
    counts
        Vessels in each group of the type.
    plan
        Last plan of the vessel type; None where it has none.
    sailed
        Whether some year booked sails each operation.
    idx
        Current time-step index.

    Returns
    -------
    FloatArray
        Energy of the mean vessel, E^lag_k, per row and operation, in GJ/year.
    FloatArray
        Energy of each group, E_p,k, the group axis first, per row and operation, in
        GJ/year.
    """
    stacks = []

    if sailed[0]:
        stacks.append(_get_operating_point(vessel, idx))

    if plan is not None and np.any(sailed[1:]):
        stacks.append(_calculate_plan_operations(vessel, limits, plan, sailed[1:]))

    operations = _join_operations(stacks)
    planned_mixes = [] if plan is None else plan.mixes

    energies = calculate_mix_energies(
        vessel,
        effects,
        [*mixes, *planned_mixes],
        operations.sea,
        operations.port,
        operations.times_sea,
        operations.times_port,
    )
    groups = range(len(mixes))

    if plan is None:
        groups_lag, counts_lag = groups, counts
    else:
        groups_lag = range(len(mixes), len(mixes) + len(planned_mixes))
        counts_lag = plan.counts

    e_lag_k = _calculate_mean_energy(vessel, energies, groups_lag, counts_lag)
    e_k = []

    for p in groups:
        e_p = _calculate_mean_energy(vessel, energies, [p], [1.0])
        e_k.append(e_p)

    return _widen(e_lag_k, sailed), _widen(np.stack(e_k), sailed)


def _widen(values: FloatArray, sailed: BoolArray) -> FloatArray:
    """Place values of the operations sailed among all operations, zero elsewhere."""
    widened = np.zeros((*values.shape[:-1], sailed.size))
    widened[..., sailed] = values

    return widened


def _get_operating_point(vessel: Vessel, idx: int) -> _Operations:
    """
    Get a vessel type's operational energy and times at its operating point.

    The fleet writes the operating point flat from the time-step on, so the
    time-step's own year stands for every year of the LP.

    Parameters
    ----------
    vessel
        Vessel type read.
    idx
        Current time-step index.

    Returns
    -------
    _Operations
        Operational energy and times of the one operation.
    """
    expectation = vessel.expectation

    sea = expectation.operational_energy_sea_condition.at[idx]
    port = expectation.operational_energy_port.at[idx]
    times_sea = expectation.time_sea_condition.at[idx]
    times_port = expectation.time_port.at[idx]

    return _Operations(
        sea={key: _as_column(value) for key, value in sea.items()},
        port={key: _as_column(value) for key, value in port.items()},
        times_sea=_as_column(times_sea),
        times_port=_as_column(times_port),
    )


def _calculate_plan_operations(
    vessel: Vessel, limits: SpeedLimits, plan: LastPlan, sailed: BoolArray
) -> _Operations:
    """
    Calculate the operations of the bins of a vessel type's last plan as it stands.

    Each bin is sailed on the route as it stands, its speeds held to the speed limits
    as they stand, which the loads and power capacities a forecast or an event
    changes move: a speed beyond them could lie off a load table.

    Parameters
    ----------
    vessel
        Vessel type sailed.
    limits
        Speed limits of the vessel type at the time-step.
    plan
        Last plan of the vessel type.
    sailed
        Whether each bin of the plan is sailed.

    Returns
    -------
    _Operations
        Operational energy and times of each bin sailed.
    """
    trip = limits.trip
    speeds = np.clip(
        plan.speeds_condition[:, sailed],
        limits.speeds_min[:, np.newaxis],
        limits.speeds_max[:, np.newaxis],
    )

    operations = [calculate_operations(vessel, trip, column) for column in speeds.T]

    raw_sea = stack_per_key([operation.energy_sea for operation in operations])
    raw_port = stack_per_key([operation.energy_port for operation in operations])
    sea, port = calculate_operational_energy(vessel, raw_sea, raw_port)

    return _Operations(
        sea=sea,
        port=port,
        times_sea=stack_bins([operation.times_sea for operation in operations]),
        times_port=stack_bins([operation.times_port for operation in operations]),
    )


def _join_operations(stacks: Sequence[_Operations]) -> _Operations:
    """Join stacks of operations into one, in their order."""
    return _Operations(
        sea=_concatenate_per_key([stack.sea for stack in stacks]),
        port=_concatenate_per_key([stack.port for stack in stacks]),
        times_sea=np.concatenate([stack.times_sea for stack in stacks], axis=-1),
        times_port=np.concatenate([stack.times_port for stack in stacks], axis=-1),
    )


def _calculate_mean_energy(
    vessel: Vessel,
    energies: MixEnergies,
    groups: Sequence[int],
    counts: Sequence[float],
) -> FloatArray:
    """
    Calculate the energy of the mean vessel of groups per energy row and operation.

    Parameters
    ----------
    vessel
        Vessel type of the groups.
    energies
        Energies of technology mixes at the operations, among them the mix of each
        group.
    groups
        Index of the mix of each group among the energies' mixes.
    counts
        Vessels in each group.

    Returns
    -------
    FloatArray
        Residual energy of the groups' mean vessel, per row and operation, in GJ/year.
    """
    sea_leg, port = calculate_group_energy(vessel, energies, groups, counts)
    return _stack_rows(sea_leg, port)


def _transfer_booking(vessel: Vessel, booking: _Booking, steps: range) -> None:
    """
    Store a vessel type's booking on its expectation.

    Parameters
    ----------
    vessel
        Vessel type booked.
    booking
        Booking of its energy rows over the years booked.
    steps
        Time-steps of the years booked.
    """
    expectation = vessel.expectation
    years = slice(steps.start, steps.stop)
    legs = len(vessel.route.get_legs())

    need_sea, need_port = _split_rows(booking.need, legs)
    window_sea, window_port = _split_rows(booking.window, legs)
    credit_sea, credit_port = _split_rows(booking.largest_own_credit, legs)

    expectation.energy_need_sea.at[years] = need_sea
    expectation.energy_need_port.at[years] = need_port
    expectation.energy_window_sea.at[years] = window_sea
    expectation.energy_window_port.at[years] = window_port
    expectation.largest_own_credit_sea.at[years] = credit_sea
    expectation.largest_own_credit_port.at[years] = credit_port


def _find_negative_bookings(
    fleets: dict[str, Fleet], dates: Mapping[int, str], scope: BunkerScopeID
) -> list[_NegativeBooking]:
    """
    Find the energy rows a bunkering LP booked below zero at its solution.

    A row is below zero where a group's own booking or its need is, by more than a
    remainder of floating-point arithmetic. The rows read are those of every year
    the LP holds, of each vessel type in the years the LP held it, at its count
    there.

    Parameters
    ----------
    fleets
        All fleets in the simulation.
    dates
        Date of each year the LP holds, by the index of its time-step.
    scope
        Scope of the bunkering LP.

    Returns
    -------
    list[_NegativeBooking]
        The rows below zero per vessel type and energy demand type.
    """
    negatives: list[_NegativeBooking] = []

    for fleet in fleets.values():
        counts = fleet.expectation.count

        for vessel in fleet.vessels:
            count = counts[vessel.name, scope]
            held = {step: date for step, date in dates.items() if count[step] > 0.0}

            if held:
                negatives += _find_negative_rows(vessel, held)

    return negatives


def _find_negative_rows(
    vessel: Vessel, dates: Mapping[int, str]
) -> list[_NegativeBooking]:
    """
    Find a vessel type's energy rows booked below zero at the solution.

    Parameters
    ----------
    vessel
        Vessel type booked.
    dates
        Date of each year read, by the index of its time-step.

    Returns
    -------
    list[_NegativeBooking]
        The rows below zero per energy demand type, over the years read.
    """
    own_per_year = []
    need_per_year = []

    for step in dates:
        own, need = _calculate_bookings_at_solution(vessel, step)
        own_per_year.append(own)
        need_per_year.append(need)

    year_dates = list(dates.values())
    legs = len(vessel.route.get_legs())

    own_bookings = _join_rows(np.stack(own_per_year, axis=-1), legs)
    needs = _join_rows(np.stack(need_per_year, axis=-1), legs)
    negatives = []

    for key, own_booking in own_bookings.items():
        is_negative = (own_booking < 0.0) | (needs[key] < 0.0)

        if is_negative.any():
            years = np.flatnonzero(np.any(is_negative, axis=0))
            negatives.append(
                _NegativeBooking(
                    vessel=vessel.name,
                    demand_type=key,
                    first_year=year_dates[years[0]],
                    last_year=year_dates[years[-1]],
                    rows=int(np.sum(is_negative)),
                    smallest_own_booking=float(np.min(own_booking)),
                    smallest_need=float(np.min(needs[key])),
                )
            )

    return negatives


def _calculate_bookings_at_solution(
    vessel: Vessel, step: int
) -> tuple[FloatArray, FloatArray]:
    """
    Calculate the bookings of a vessel type's energy rows of a year at the solution.

    Parameters
    ----------
    vessel
        Vessel type booked.
    step
        Index of the time-step of the year read.

    Returns
    -------
    FloatArray
        A group's own booking, the energy of the plan's mean vessel less the largest
        own credit, per row, in GJ/year.
    FloatArray
        Need of each row, in GJ/year.
    """
    expectation = vessel.expectation
    credit_sea = expectation.largest_own_credit_sea.at[step]
    credit_port = expectation.largest_own_credit_port.at[step]
    largest_own_credit = _stack_rows(credit_sea, credit_port)

    need_op, _, q_lag_op, _, q_lag_k, m, t = _get_solution(vessel, step)

    # the change the moved work makes to the energy booked at the operating point
    moved_k = q_lag_k @ (m * t)
    moved_op = q_lag_op * np.sum(m)

    # a group's own booking, E^lag(z) less its credit, and the need, snapped against
    # the largest of the row's own operands: work moved off the operating point
    # whole cancels its energy there to a remainder of that size, no booking below
    # zero
    operands = np.abs([need_op, q_lag_op, moved_k, moved_op, largest_own_credit])
    scale = np.max(operands, axis=0)

    own = drop_negligible(q_lag_op + moved_k - moved_op - largest_own_credit, scale)
    need = drop_negligible(need_op + moved_k - moved_op, scale)

    return own, need


def _get_solution(vessel: Vessel, step: int) -> _Solution:
    """
    Get a vessel type's energy rows of a year at the solution of a bunkering LP.

    The booking and the work moved are stored per year; the bins are one table for
    every year of the LP.

    Parameters
    ----------
    vessel
        Vessel type read.
    step
        Index of the time-step of the year read.

    Returns
    -------
    _Solution
        The rows' need and energies at the operating point and the bins, and the
        work the LP moved.
    """
    expectation = vessel.expectation
    bins = expectation.speed_bins

    need_sea = expectation.energy_need_sea.at[step]
    need_port = expectation.energy_need_port.at[step]
    need_op = _stack_rows(need_sea, need_port)
    q_op, q_lag_op = _get_operating_energies(vessel, step)

    if bins is None:
        q_k = q_lag_k = np.zeros((need_op.size, 0))
        m = t = np.zeros(0)
    else:
        q_k = _stack_rows(bins.energy_sea_leg, bins.energy_port)
        q_lag_k = _stack_rows(bins.booked_energy_sea_leg, bins.booked_energy_port)
        m = expectation.moved_work_shares[step]
        t = calculate_ship_years_per_work(bins)

    return _Solution(need_op, q_op, q_lag_op, q_k, q_lag_k, m, t)


def _join_rows(values: FloatArray, legs: int) -> dict[EnergyDemandID, FloatArray]:
    """
    Join a vessel type's values per energy row by energy demand type.

    Parameters
    ----------
    values
        Values per row (``_stack_rows``), the row axis first.
    legs
        Number of legs of the vessel's route.

    Returns
    -------
    dict[EnergyDemandID, FloatArray]
        Values of the rows of each energy demand type, at sea, then in port.
    """
    return _join_per_demand(*_split_rows(values, legs))


def _join_per_demand(
    sea: Mapping[EnergyDemandID, FloatArray | Sequence[float]],
    port: Mapping[EnergyDemandID, FloatArray | Sequence[float]],
) -> dict[EnergyDemandID, FloatArray]:
    """Join a vessel type's values at sea and in port per demand type, rows first."""
    joined: dict[EnergyDemandID, FloatArray] = {}

    for key, values in sea.items():
        rows = (values, port[key]) if key in port else (values,)
        joined[key] = np.concatenate(rows)

    return joined


def _stack_rows(
    sea_leg: Mapping[EnergyDemandID, FloatArray | Sequence[FloatLike]],
    port: Mapping[EnergyDemandID, FloatArray | Sequence[FloatLike]],
) -> FloatArray:
    """
    Stack a vessel type's values per energy row, the row axis first.

    The rows are those at sea per energy demand type and leg, then those in port per
    energy demand type and port call, in the order of the vessel's expectation.

    Parameters
    ----------
    sea_leg
        Values at sea per energy demand type, the leg axis first.
    port
        Values in port per energy demand type, the port axis first.

    Returns
    -------
    FloatArray
        Values per row.
    """
    values = [sea_leg[key] for key in EnergyDemandID]
    values += [port[key] for key in PORT_ENERGY_DEMANDS]

    return np.concatenate([np.asarray(value, dtype=float) for value in values])


def _split_rows(
    values: FloatArray, legs: int
) -> tuple[dict[EnergyDemandID, FloatArray], dict[EnergyDemandID, FloatArray]]:
    """
    Split a vessel type's values per energy row (``_stack_rows``) at sea and in port.

    Parameters
    ----------
    values
        Values per row.
    legs
        Number of legs of the vessel's route.

    Returns
    -------
    dict[EnergyDemandID, FloatArray]
        Values at sea per energy demand type, the leg axis first.
    dict[EnergyDemandID, FloatArray]
        Values in port per energy demand type, the port axis first.
    """
    sea_rows = len(EnergyDemandID) * legs

    sea = np.split(values[:sea_rows], len(EnergyDemandID))
    port = np.split(values[sea_rows:], len(PORT_ENERGY_DEMANDS))

    return dict(zip(EnergyDemandID, sea, strict=True)), dict(
        zip(PORT_ENERGY_DEMANDS, port, strict=True)
    )


def _as_column(values: Sequence[FloatLike]) -> FloatArray:
    """Return values of one operation as a stack of one, on a last axis."""
    return np.asarray(values, dtype=float)[:, np.newaxis]


def _concatenate_per_key(
    energies: Sequence[Mapping[EnergyDemandID, FloatArray]],
) -> dict[EnergyDemandID, FloatArray]:
    """Join stacks of operations' energy on their last axis, per energy demand type."""
    return {
        key: np.concatenate([energy[key] for energy in energies], axis=-1)
        for key in energies[0]
    }
