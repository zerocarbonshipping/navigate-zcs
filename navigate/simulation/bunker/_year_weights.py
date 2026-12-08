# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

r"""
Weigh the years of the bunkering LP by their discount to the time step it runs at.

A year block holds the annual rates of its year: its costs, right-hand sides and
the duals of its rows are per year. The objective adds each year's costs times the
block's weight, the sum of the discount factors of the years its date stands for,

    \omega_j = \sum_\tau (1 + \delta)^{-(\tau - \tau_0)},

over the years \tau from the date \tau_j of year j to the next date, a fractional
year counted pro rata, with \tau_0 the date of the time step and \delta the deck's
``DiscountRate``. The last date stands for as many years as the step ending at it.
The objective is so the present value at \tau_0 of the costs of every year, and a
row's dual divided by \omega_j is the annual price of its year.

Each year's rates stand for every year to the next date, so on a grid coarser than
yearly a block is an endpoint approximation of the years between. On a yearly grid
\omega_j = (1 + \delta)^{-(\tau_j - \tau_0)}, and at the default rate of zero every
weight is 1. The existing scope holds the step's own year alone, at weight 1.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

import numpy as np

from navigate.util import step_lengths

if TYPE_CHECKING:
    from navigate.simulation.bunker._solver import Constraint, Variable
    from navigate.simulation.bunker._year_block import YearBlock
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm
    from navigate.util.types_ import FloatArray


def calculate_year_weights(timeline: FloatArray, idx: int, rate: float) -> FloatArray:
    """
    Calculate the weight of each year of the LP, from a time step to the last date.

    Parameters
    ----------
    timeline
        Dates of the whole timeline, in years; the years a date stands for come from
        it whole, never from a slice.
    idx
        Index of the time step the LP is built for.
    rate
        Discount rate, per year.

    Returns
    -------
    FloatArray
        Weight of each date from the time step on, in discounted years.
    """
    lengths = step_lengths(timeline)

    # the years from each date to the next, the last date as many as the step ending
    # at it
    spans = np.append(lengths[1:], lengths[-1])[idx:]
    starts = timeline[idx:] - timeline[idx]

    weights = np.empty(starts.size)

    for j, (start, span) in enumerate(zip(starts, spans, strict=True)):
        weights[j] = _sum_discount_factors(start, span, rate)

    return weights


def set_annual_cost(
    alg: BunkerAlgorithm, block: YearBlock, variable: Variable, cost: float
) -> None:
    """
    Set a variable's objective coefficient to its annual cost, weighted by its year.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        Year block the variable belongs to.
    variable
        Variable whose cost is set.
    cost
        Cost of a unit of the variable in its year, in currency.
    """
    alg.model.set_cost(variable, block.weight * cost)


def get_annual_dual(
    alg: BunkerAlgorithm, block: YearBlock, constraint: Constraint
) -> float:
    """
    Return the dual of a row at the last solution, per unit of its year's rates.

    Parameters
    ----------
    alg
        The algorithm instance, solved.
    block
        Year block the row belongs to.
    constraint
        The row.

    Returns
    -------
    float
        The change of the year's cost per unit the row's right-hand side rises by.
    """
    return alg.model.dual(constraint) / block.weight


def _sum_discount_factors(start: float, span: float, rate: float) -> float:
    """
    Sum the discount factors of the years from a start, a fractional year pro rata.

    Parameters
    ----------
    start
        Years from the time step to the first year.
    span
        Number of years summed, whole or not.
    rate
        Discount rate, per year.

    Returns
    -------
    float
        The sum of the discount factors, in discounted years.
    """
    whole = math.floor(span)
    years = start + np.arange(whole)

    factors = (1.0 + rate) ** -years
    remainder = (span - whole) * (1.0 + rate) ** -(start + whole)

    return float(np.sum(factors) + remainder)
