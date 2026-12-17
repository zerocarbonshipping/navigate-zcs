# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Transfer the cargo-miles on each leg of the work each vessel type sailed."""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from navigate.simulation.bunker._moved_work import (
    calculate_moved_work_changes,
    get_moved_work,
)

if TYPE_CHECKING:
    from navigate.simulation.bunker._moved_work import MovedWork
    from navigate.simulation.bunker._year_block import YearBlock
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm
    from navigate.util.types_ import FloatArray


def transfer_cargo_miles(alg: BunkerAlgorithm, block: YearBlock) -> None:
    """
    Transfer the cargo-miles on each leg, actual and nominal, each vessel type sailed.

    The work a vessel type moves to its speed bins leaves its cargo-miles in all as
    they are, but not on each leg where the route's sailing conditions differ in
    utilization. The cargo-miles a vessel sailed on a leg are the operating point's
    less what its share of the moved work takes off them (``_moved_work``), as the
    energy delivered is (dual_solution): the operating point's exactly where the type
    moved no work.

    Every vessel type in the block gets them at the block's year, in both scopes,
    after each solve, so that the regulations are settled on the work sailed, by
    the threshold adjustment between the two solves among others
    (navigate.simulation.policy).

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The year block.
    """
    idx = block.idx
    model = alg.model

    for vessel in block.vessels.values():
        expectation = vessel.expectation

        actual = expectation.cargo_miles_leg.at[idx]
        nominal = expectation.cargo_miles_leg_nominal.at[idx]
        moved = get_moved_work(block, vessel)

        if moved is not None:
            bins = moved.bins
            variables = moved.variables.values()
            count = block.counts[vessel.name]
            work = np.array([model.value(variable) for variable in variables]) / count

            # where no work moved, the operating point's are the cargo-miles sailed
            if np.any(work):
                actual = _calculate_sailed(moved, work, bins.cargo_miles_leg, actual)
                nominal = _calculate_sailed(
                    moved, work, bins.cargo_miles_leg_nominal, nominal
                )

        expectation.cargo_miles_leg_sailed.at[idx] = actual
        expectation.cargo_miles_leg_nominal_sailed.at[idx] = nominal


def _calculate_sailed(
    moved: MovedWork,
    work: FloatArray,
    cargo_miles_bins: FloatArray,
    cargo_miles: list[float],
) -> list[float]:
    """
    Calculate the cargo-miles of one kind on each leg of the work a type sailed.

    Parameters
    ----------
    moved
        Moved work of the vessel type.
    work
        Work a vessel moved to each bin with a variable, in the order of
        ``MovedWork.variables``, in days/year.
    cargo_miles_bins
        Cargo-miles of each bin on each leg, the leg first, in cargo-miles/year.
    cargo_miles
        Cargo-miles of the operating point on each leg, in cargo-miles/year.

    Returns
    -------
    list[float]
        Cargo-miles sailed on each leg, in cargo-miles/year.
    """
    changes = calculate_moved_work_changes(moved, cargo_miles_bins, cargo_miles)
    moved_changes = changes[:, list(moved.variables)]

    sailed: list[float] = (np.asarray(cargo_miles) - moved_changes @ work).tolist()
    return sailed
