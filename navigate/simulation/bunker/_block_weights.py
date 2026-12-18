# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

r"""
Weigh the date blocks of the bunkering LP by their discount to the time step it runs at.

A date block holds the annual rates of its held date: its costs, right-hand sides
and the duals of its rows are per year. The objective adds each block's costs times
its period weight, the sum of the discount factors of the years of its period
(``HeldDates`` in navigate.util),

    \omega_j = \sum_\tau (1 + \delta)^{-(\tau - \tau_0)},

over the years \tau of the period of block j, from its date \tau_j, a fractional
year counted pro rata, with \tau_0 the date of the time step and \delta the deck's
``DiscountRate``. The objective is so the present value at \tau_0 of the costs of
every year, and a row's dual divided by \omega_j is the annual price of its block.

A block's rates stand for every year of its period, so where a period is longer
than a year a block is an endpoint approximation of the years in it. Where every
period is a year, \omega_j = (1 + \delta)^{-(\tau_j - \tau_0)}, and at the default
rate of zero every weight is 1. The existing scope realises the step's own date
alone, for one year, at weight 1.

A producer's EPC sector instead stands for the block's gap, as the orders of the
date do (``_epc``). Its rates weigh by the date's discount per year, over the
\Delta_j years of the gap,

    \Omega_j = \omega_j \Delta_j / \Delta^+_j

with \Delta^+_j the years of the period. Where gap and period are equal,
\Omega_j = \omega_j.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    from navigate.simulation.bunker._date_block import DateBlock
    from navigate.simulation.bunker._solver import Constraint, Variable
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm
    from navigate.util import HeldDates
    from navigate.util.types_ import FloatArray


def calculate_period_weights(
    timeline: FloatArray, held: HeldDates, rate: float
) -> FloatArray:
    """
    Calculate the weight of each held date of the LP, over its period.

    Parameters
    ----------
    timeline
        Dates of the whole timeline, in years.
    held
        The dates the LP holds, the time step it is built for first.
    rate
        Discount rate, per year.

    Returns
    -------
    FloatArray
        Weight of each held date, in discounted years.
    """
    starts = timeline[held.steps] - timeline[held.steps[0]]
    period_weights = np.empty(starts.size)

    for j, (start, period) in enumerate(zip(starts, held.periods, strict=True)):
        period_weights[j] = _sum_discount_factors(start, period, rate)

    return period_weights


def calculate_gap_weights(period_weights: FloatArray, held: HeldDates) -> FloatArray:
    """
    Calculate the weight of a rate a year over the gap of each held date.

    Parameters
    ----------
    period_weights
        Weight of each held date over its period, in discounted years.
    held
        The dates the LP holds.

    Returns
    -------
    FloatArray
        Weight of each held date over its gap, in discounted years.
    """
    gap_weights: FloatArray = period_weights * held.gaps / held.periods
    return gap_weights


def set_period_cost(
    alg: BunkerAlgorithm, block: DateBlock, variable: Variable, cost: float
) -> None:
    """
    Set a variable's objective coefficient to its cost a year, weighted by its period.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        Date block the variable belongs to.
    variable
        Variable whose cost is set.
    cost
        Cost of a unit of the variable a year over the block's period, in currency.
    """
    alg.model.set_cost(variable, block.period_weight * cost)


def set_gap_cost(
    alg: BunkerAlgorithm, block: DateBlock, variable: Variable, cost: float
) -> None:
    """
    Set a variable's objective coefficient to its cost a year, weighted by its gap.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        Date block the variable belongs to.
    variable
        Variable whose cost is set.
    cost
        Cost of a unit of the variable a year over the block's gap, in currency.
    """
    alg.model.set_cost(variable, block.gap_weight * cost)


def get_period_dual(
    alg: BunkerAlgorithm, block: DateBlock, constraint: Constraint
) -> float:
    """
    Return the dual of a row at the last solution, per unit of its block's rates.

    Parameters
    ----------
    alg
        The algorithm instance, solved.
    block
        Date block the row belongs to.
    constraint
        The row.

    Returns
    -------
    float
        The change of a year's cost in the block's period per unit the row's
        right-hand side rises by.
    """
    return alg.model.dual(constraint) / block.period_weight


def get_gap_dual(
    alg: BunkerAlgorithm, block: DateBlock, constraint: Constraint
) -> float:
    """
    Return the dual of a row at the last solution, per unit a year over its gap.

    Parameters
    ----------
    alg
        The algorithm instance, solved.
    block
        Date block the row belongs to.
    constraint
        The row.

    Returns
    -------
    float
        The change of the gap's cost a year per unit the row's right-hand side
        rises by.
    """
    return alg.model.dual(constraint) / block.gap_weight


def _sum_discount_factors(start: float, period: float, rate: float) -> float:
    """
    Sum the discount factors of the years of a period, a fractional year pro rata.

    Parameters
    ----------
    start
        Years from the time step to the period's first year.
    period
        Length of the period, in years, whole or not.
    rate
        Discount rate, per year.

    Returns
    -------
    float
        The sum of the discount factors, in discounted years.
    """
    whole = math.floor(period)
    years = start + np.arange(whole)

    factors = (1.0 + rate) ** -years
    remainder = (period - whole) * (1.0 + rate) ** -(start + whole)

    return float(np.sum(factors) + remainder)
