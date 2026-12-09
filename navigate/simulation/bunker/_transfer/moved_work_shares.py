# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Transfer the share of each vessel type's work the LP moved to each speed bin."""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from navigate.simulation.bunker._moved_work import get_moved_work
from navigate.util import DAYS_PER_YEAR, subtract

if TYPE_CHECKING:
    from navigate.core.nodes.vessel import Vessel
    from navigate.simulation.bunker._year_block import YearBlock
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm
    from navigate.util.types_ import FloatArray


def transfer_moved_work_shares(alg: BunkerAlgorithm, block: YearBlock) -> None:
    """
    Transfer the share of each vessel type's work the LP moved to each speed bin.

    The share of bin k is m_k = w_k / D, the work moved to it in days over the days
    of a year (``_moved_work``): the fraction of the work the operating point does
    in a year that the solution does at bin k instead, taking t_k ship-years for
    each ship-year of it. The rest of the work stays at the operating point.

    Every vessel type of the fleets gets its shares at the block's year, in both
    scopes: an array in the order of the bins the LP solved with, zero for a bin
    it could not move work to, the operating point's among them, and empty for a
    type without bins. A type outside the block moved nothing. The existing scope
    solves a time-step after the expected one, so its shares replace those of the
    expected scope at the time-step, and those of the time-steps before stay as it
    left them.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The year block.
    """
    idx = block.idx

    for fleet in alg.fleets.values():
        for vessel in fleet.vessels:
            shares = _calculate_shares(alg, block, vessel)
            vessel.expectation.moved_work_shares[idx] = shares


def _calculate_shares(
    alg: BunkerAlgorithm, block: YearBlock, vessel: Vessel
) -> FloatArray:
    """
    Calculate the share of a vessel type's work the LP moved to each of its bins.

    A value of the LP below the solver's tolerance is zero, and so is the work left at
    the operating point where it lies within that tolerance of none: the shares are
    then scaled to the whole work, so that the fleet can take a choice of one bin
    literally, as that bin exactly (``calculate_speed_mix`` in
    navigate.simulation.fleet). Shares that add up to more than the whole work, by the
    solver's tolerance, are scaled down to it.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The year block.
    vessel
        Vessel type whose shares are calculated.

    Returns
    -------
    FloatArray
        Share of the work at each bin, fraction; empty where the type has no bins.
    """
    bins = vessel.expectation.speed_bins
    if bins is None:
        return np.zeros(0)

    if vessel.name not in block.vessels:
        return np.zeros_like(bins.operating_shares)

    moved = get_moved_work(block, vessel)
    if moved is None:
        return np.zeros_like(bins.operating_shares)

    tolerance = alg.options.solution_tolerance
    works = np.zeros_like(bins.operating_shares)

    for k, variable in moved.variables.items():
        work = alg.model.value(variable)
        works[k] = work if work >= tolerance else 0.0

    total = float(np.sum(works))
    work_left = subtract(DAYS_PER_YEAR, total, tolerance=tolerance)

    if work_left > 0.0:
        return works / DAYS_PER_YEAR

    return works / total
