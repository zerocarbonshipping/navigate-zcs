# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Transfer the cargo-miles on each leg of the work each vessel type sailed."""

from __future__ import annotations

from typing import TYPE_CHECKING

from navigate.simulation.bunker._moved_work import (
    calculate_moved_work_terms,
    get_moved_work,
)
from navigate.simulation.bunker._solver import evaluate

if TYPE_CHECKING:
    from navigate.simulation.bunker._moved_work import MovedWork
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm
    from navigate.util.types_ import FloatArray


def transfer_cargo_miles(alg: BunkerAlgorithm) -> None:
    """
    Transfer the cargo-miles on each leg, actual and nominal, each vessel type sailed.

    The work a vessel type moves to its speed bins leaves its cargo-miles in all as
    they are, but not on each leg where the route's sailing conditions differ in
    utilization. The cargo-miles sailed on a leg are the operating point's less the
    value of the moved work's terms (``_moved_work``), as the energy delivered is
    (dual_solution): the operating point's exactly where the type moved no work.

    Every vessel type in the LP gets them at the LP's time-step, in both scopes,
    after each solve, so that the regulations are settled on the work sailed, by
    the threshold adjustment between the two solves among others
    (navigate.simulation.policy).

    Parameters
    ----------
    alg
        The algorithm instance.
    """
    idx = alg.idx

    for vessel in alg.vessels.values():
        expectation = vessel.expectation

        actual = expectation.cargo_miles_leg.at[idx]
        nominal = expectation.cargo_miles_leg_nominal.at[idx]
        moved = get_moved_work(alg, vessel)

        if moved is not None:
            bins = moved.bins
            actual = _calculate_sailed(alg, moved, bins.cargo_miles_leg, actual)
            nominal = _calculate_sailed(
                alg, moved, bins.cargo_miles_leg_nominal, nominal
            )

        expectation.cargo_miles_leg_sailed.at[idx] = actual
        expectation.cargo_miles_leg_nominal_sailed.at[idx] = nominal


def _calculate_sailed(
    alg: BunkerAlgorithm,
    moved: MovedWork,
    quantity_bins: FloatArray,
    quantity: list[float],
) -> list[float]:
    """
    Calculate the cargo-miles of one kind on each leg of the work a type sailed.

    Parameters
    ----------
    alg
        The algorithm instance.
    moved
        Moved work of the vessel type.
    quantity_bins
        Cargo-miles of each bin on each leg, the leg first, in cargo-miles/year.
    quantity
        Cargo-miles of the operating point on each leg, in cargo-miles/year.

    Returns
    -------
    list[float]
        Cargo-miles sailed on each leg, in cargo-miles/year.
    """
    sailed = []

    for leg, operating_point in enumerate(quantity):
        terms = calculate_moved_work_terms(moved, quantity_bins[leg], operating_point)
        sailed.append(operating_point - evaluate(alg.model, terms))

    return sailed
