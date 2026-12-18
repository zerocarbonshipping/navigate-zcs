# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
The totals of each vessel type the bunkering LP holds, and a vessel's value of them.

The LP holds the n vessels of a type as one, n the type's count, an input of the
block (``DateBlock.counts``): each column of the type is the total of its vessels.
The docstrings of the package write a column's letter for that total, b the fuel
bunkered, x and y the fuel spent at sea and in port, m the fuel in tank, s the
shore power drawn and w_k the work moved to speed bin k, and a vessel's value as
the total over n. A row of the type holds n times a vessel's quantity on its
right-hand side, while the coefficients of its columns stay a vessel's, so that
the costs and the duals are per unit, whatever the count; the rows of a speed
change bring the block before to the block's count (speed_change). A row that holds
several types, such as a fuel's balance, adds their totals.

The bunkering writes a vessel's values on the vessel, the totals over the count,
each zero where its total lies below its type's tolerance
(``calculate_total_tolerance`` in navigate.util).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from navigate.util import calculate_total_tolerance

if TYPE_CHECKING:
    from navigate.simulation.bunker._date_block import DateBlock
    from navigate.simulation.bunker._solver import Variable
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm


def get_vessel_value(
    alg: BunkerAlgorithm, block: DateBlock, v: str, variable: Variable
) -> float:
    """
    Return a vessel's value of a column of its type at the last solution.

    Parameters
    ----------
    alg
        The algorithm instance, solved.
    block
        Date block the column belongs to.
    v
        Name of the vessel type.
    variable
        A column of the vessel type, a total of its vessels.

    Returns
    -------
    float
        The column's value over the type's count, zero where the value lies below
        the type's tolerance.
    """
    count = block.counts[v]
    total = alg.model.value(variable)
    tolerance = calculate_total_tolerance(alg.options.solution_tolerance, count)

    return 0.0 if total < tolerance else total / count
