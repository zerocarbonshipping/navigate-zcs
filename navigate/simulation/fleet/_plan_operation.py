# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
The operations a vessel type's energy rows are booked at, and the layout of the rows.

A year's rows are booked at an operation: the share of the year a ship sails at each
of the operations booked, the LP's operating point first, then the bins of the type's
last plan (``booking``). The booking of the bunkering LPs and the technology
valuation both read the type's energy at those operations, row by row.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, NamedTuple

import numpy as np

from navigate.core.enum_ import PORT_ENERGY_DEMANDS, EnergyDemandID
from navigate.simulation.fleet._speed_mix import stack_bins, stack_per_key
from navigate.simulation.fleet.operation import calculate_operations
from navigate.simulation.fleet.technology_effect import (
    calculate_group_energy,
    calculate_operational_energy,
)

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from navigate.core.expectations.last_plan import LastPlan
    from navigate.core.expectations.speed_bins import SpeedBins
    from navigate.core.nodes.vessel import Vessel
    from navigate.simulation.fleet._residual_energy import MixEnergies
    from navigate.simulation.fleet.speed_range import SpeedLimits
    from navigate.util.types_ import BoolArray, FloatArray, FloatLike


class OperationStack(NamedTuple):
    """
    A vessel's operational energy and times at a stack of operations.

    The operations are on the last axis of every value.
    """

    sea: dict[EnergyDemandID, FloatArray]
    port: dict[EnergyDemandID, FloatArray]
    times_sea: FloatArray
    times_port: FloatArray


def can_move_work(bins: SpeedBins | None, steps: range) -> BoolArray:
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


def calculate_booked_operations(
    plan: LastPlan | None, moves_work: BoolArray, steps: range
) -> FloatArray:
    """
    Calculate the operation each year's rows are booked at.

    An operation is the share of the year at each of the operations booked, the LP's
    operating point first, then the bins of the last plan: the whole year at the
    operating point, or the plan's shares of its bins in a year that moves work.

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


def calculate_sailed_operations(
    vessel: Vessel,
    limits: SpeedLimits,
    plan: LastPlan | None,
    sailed: BoolArray,
    idx: int,
) -> OperationStack:
    """
    Calculate a vessel type's operational energy and times at the operations sailed.

    The operations are those of ``calculate_booked_operations`` that some year books
    sails, in its order.

    Parameters
    ----------
    vessel
        Vessel type sailed.
    limits
        Speed limits of the vessel type at the time-step.
    plan
        Last plan of the vessel type; None where it has none.
    sailed
        Whether some year booked sails each operation.
    idx
        Current time-step index.

    Returns
    -------
    OperationStack
        Operational energy and times of each operation sailed.
    """
    stacks = []

    if sailed[0]:
        stacks.append(_get_operating_point(vessel, idx))

    if plan is not None and np.any(sailed[1:]):
        stacks.append(_calculate_plan_operations(vessel, limits, plan, sailed[1:]))

    return _join_operations(stacks)


def calculate_mean_energy(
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
    return stack_rows(sea_leg, port)


def stack_rows(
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


def split_rows(
    values: FloatArray, legs: int
) -> tuple[dict[EnergyDemandID, FloatArray], dict[EnergyDemandID, FloatArray]]:
    """
    Split a vessel type's values per energy row (``stack_rows``) at sea and in port.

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


def _get_operating_point(vessel: Vessel, idx: int) -> OperationStack:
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
    OperationStack
        Operational energy and times of the one operation.
    """
    expectation = vessel.expectation

    sea = expectation.operational_energy_sea_condition.at[idx]
    port = expectation.operational_energy_port.at[idx]
    times_sea = expectation.time_sea_condition.at[idx]
    times_port = expectation.time_port.at[idx]

    return OperationStack(
        sea={key: _as_column(value) for key, value in sea.items()},
        port={key: _as_column(value) for key, value in port.items()},
        times_sea=_as_column(times_sea),
        times_port=_as_column(times_port),
    )


def _calculate_plan_operations(
    vessel: Vessel, limits: SpeedLimits, plan: LastPlan, sailed: BoolArray
) -> OperationStack:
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
    OperationStack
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

    return OperationStack(
        sea=sea,
        port=port,
        times_sea=stack_bins([operation.times_sea for operation in operations]),
        times_port=stack_bins([operation.times_port for operation in operations]),
    )


def _join_operations(stacks: Sequence[OperationStack]) -> OperationStack:
    """Join stacks of operations into one, in their order."""
    return OperationStack(
        sea=_concatenate_per_key([stack.sea for stack in stacks]),
        port=_concatenate_per_key([stack.port for stack in stacks]),
        times_sea=np.concatenate([stack.times_sea for stack in stacks], axis=-1),
        times_port=np.concatenate([stack.times_port for stack in stacks], axis=-1),
    )


def _concatenate_per_key(
    energies: Sequence[Mapping[EnergyDemandID, FloatArray]],
) -> dict[EnergyDemandID, FloatArray]:
    """Join stacks of operations' energy on their last axis, per energy demand type."""
    return {
        key: np.concatenate([energy[key] for energy in energies], axis=-1)
        for key in energies[0]
    }
