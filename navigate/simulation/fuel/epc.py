# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

r"""
A producer's EPC sector: its costs, its decay over each gap and its capacity.

A producer with a finite, positive EpcCapacity has an EPC sector, the firms that
engineer and build its plants. Its capacity is the capital of the plants it can
deliver a year, which the plants ordered at a held date of the expected bunkering
take as slots over its gap (``HeldDates`` in navigate.util), at a price rising with
the share of the capacity they use (``bunker/_epc``). Each year the capacity loses
\phi^0 of itself and, of an idle share g of it, a further

    \Phi(g) = \sum_\sigma \phi_\sigma \min(X_\sigma, (g - X_{<\sigma})^+)

with X_\sigma the share of capacity of idle band \sigma, X_{<\sigma} that of the
bands before it, and \phi_\sigma its rate, which never falls from band to band.
Over a gap of \Delta years the capacity keeps \beta = (1 - \phi^0)^\Delta of itself
with nothing idle and (1 - \phi^0 - \Phi(1))^\Delta fully idle, and in between
loses \Lambda_\sigma = \phi_\sigma s(\Delta) for each unit of band \sigma it holds
idle over the gap, with the secant

    s(\Delta) = [(1 - \phi^0)^\Delta - (1 - \phi^0 - \Phi(1))^\Delta] / \Phi(1)

so that the rule is exact for a gap of a year and for a gap fully used or fully
idle. The sector adds capacity at Z per unit a year, and the slots of utilization
tier q of J cost Y q / J; both are calibrated once, at the first step, from the
margin m, the normal utilization u, the idle share there g = 1 - u, the decay and
the discount rate r.

The step's commitment writes the capacity at the next step by the same rule, over
the time step, the gap of the step's own date, from the capital of the plants
committed and the investment the expected bunkering foresaw for the step.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from navigate.util import calculate_kept_fraction, divide_nonzero

if TYPE_CHECKING:
    from navigate.core.epc_sector import EpcSector
    from navigate.core.nodes.producer import Producer
    from navigate.util import HeldDates
    from navigate.util.types_ import FloatArray


def initialize_epc_sector(producer: Producer, discount_rate: float) -> None:
    """
    Write the producer's EPC capacity and, with a sector, its costs per step.

    The capacity at every step is the EpcCapacity, as nothing decays before the first
    step that orders: INF without a sector, and 0 where no plant may be ordered.

    Parameters
    ----------
    producer
        The producer.
    discount_rate
        Rate per year the expected bunkering discounts later years at.
    """
    expectation = producer.expectation
    sector = producer.epc_sector

    expectation.epc_capacity[:] = producer.epc_capacity

    if sector is None:
        return

    cost, tier_slope = _calibrate_epc_costs(sector, discount_rate)
    expectation.epc_investment_cost[:] = cost
    expectation.epc_tier_slope[:] = tier_slope


def calculate_epc_decay(producer: Producer, held: HeldDates) -> None:
    """
    Calculate the decay of the producer's EPC sector over the gap of each held date.

    The time step's commitment decays the capacity over the gap of the step's own
    date (``commit_epc_capacity``).

    Parameters
    ----------
    producer
        The producer.
    held
        The dates the expected bunkering holds, the time-step's first.
    """
    expectation = producer.expectation
    sector = producer.epc_sector

    if sector is None:
        return

    kept = calculate_kept_fraction(1.0 - sector.decay, held.gaps)
    expectation.epc_kept[held.steps] = kept

    # the secant divides by the loss of a fully idle year, and without one no band
    # loses anything idle
    if sector.full_idle_loss == 0.0:
        return

    secants = _calculate_secants(sector, held.gaps)
    band_losses = zip(expectation.epc_idle_loss, sector.idle_decays, strict=True)

    for loss, rate in band_losses:
        loss[held.steps] = rate * secants


def _calibrate_epc_costs(
    sector: EpcSector, discount_rate: float
) -> tuple[float, float]:
    r"""
    Return the cost of capacity and the tier slope that price a slot at the margin.

    At the normal utilization u the slots fill the tiers below J u, a whole number,
    and the gross value of the next slot, its price and the idle loss it saves, lies
    midway between the adders of the two tiers meeting there, Y (u - 1/(2J)). A unit
    of capacity then earns a year the rents of the tiers it fills,

        \rho = u^2 / (2 (u - 1/(2J)))

    times that value. Bought every year at u, it pays for itself where those rents,
    discounted over the life it keeps, equal its cost, and Y makes the slot price,
    the gross value less the idle loss \Phi'(g) Z, equal to the margin m:

        Z = \rho m / (r + \phi_u - \rho \Phi'(g))
        Y = (m + \Phi'(g) Z) / (u - 1/(2J))

    with g = 1 - u the idle share, \Phi'(g) the rate of the band holding it and
    \phi_u = \phi^0 + \Phi(g) + u \Phi'(g) the capacity a unit more loses a year at
    u. The denominator of Z is zero only where the sector is free to keep
    (``EpcSector.is_free_to_keep``), and then Y needs no Z: it is returned as 0,
    which only a sector that cannot grow holds, as the parser refuses one that can.

    Parameters
    ----------
    sector
        The producer's EPC inputs.
    discount_rate
        Rate per year the expected bunkering discounts later years at.

    Returns
    -------
    tuple[float, float]
        The cost Z of a unit of capacity a year, and the tier slope Y, both shares
        of capital.
    """
    u = sector.normal_utilization
    m = sector.margin
    g = sector.normal_idle
    r = discount_rate

    midpoint = u - 1.0 / (2 * sector.tiers)
    rho = u**2 / (2.0 * midpoint)

    idle_loss_slope = sector.idle_decays[sector.find_idle_band(g)]
    unit_loss = sector.decay + _calculate_idle_loss(sector, g) + u * idle_loss_slope

    cost = float(divide_nonzero(rho * m, r + unit_loss - rho * idle_loss_slope))
    tier_slope = (m + idle_loss_slope * cost) / midpoint

    return cost, tier_slope


def _calculate_idle_loss(sector: EpcSector, idle: float) -> float:
    r"""
    Return the share of capacity a year at an idle share loses beyond the decay.

    Parameters
    ----------
    sector
        The producer's EPC inputs.
    idle
        Share of the capacity idle, g.

    Returns
    -------
    float
        The share of the capacity lost a year beyond EpcDecay, \Phi(g).
    """
    return float(np.dot(sector.idle_decays, sector.split_idle(idle)))


def _calculate_secants(sector: EpcSector, gaps: FloatArray) -> FloatArray:
    r"""
    Return the secant s(\Delta) of each gap, the years of idle loss it counts.

    Only for a sector whose idle bands lose capacity, as the secant divides by the
    loss of a fully idle year, \Phi(1).

    Parameters
    ----------
    sector
        The producer's EPC inputs.
    gaps
        The gaps, \Delta, in years.

    Returns
    -------
    FloatArray
        The secant s(\Delta) of each gap, in years.
    """
    full_loss = sector.full_idle_loss

    # a fully idle year may lose all the capacity, never more: the validation lets
    # the decay and the full loss sum to 1 within rounding
    kept_used = 1.0 - sector.decay
    kept_idle = max(kept_used - full_loss, 0.0)

    used = calculate_kept_fraction(kept_used, gaps)
    idle = calculate_kept_fraction(kept_idle, gaps)

    secants: FloatArray = (used - idle) / full_loss
    return secants


def commit_epc_capacity(
    producer: Producer, counts: FloatArray, time_step: float, idx: int
) -> None:
    """
    Write the EPC capacity from the next step on, from the capital and investment.

    The plants committed take their capital to build as slots over the step; the
    capacity they leave idle decays by the rule of the module docstring, as in the
    expected bunkering, and the investment foreseen for the step adds to it. The
    share of the capacity the plants take is the step's utilization.

    This rule is the sector's state. The expected bunkering's own next capacity can
    lie below it where capacity is worth nothing to the LP, as its idle bands may
    then hold more than the capacity left unused (``bunker/_epc``).

    Parameters
    ----------
    producer
        The producer.
    counts
        Number of plants of each plant type committed at the step.
    time_step
        Current time-step size, in years.
    idx
        Current time-step index.
    """
    sector = producer.epc_sector
    expectation = producer.expectation
    capacity = expectation.epc_capacity[idx]

    if sector is None:
        return

    # a sector whose capacity has decayed to none takes no orders and stays at none
    if capacity == 0.0:
        return

    capitals = [plant.expectation.capital_to_build[idx] for plant in producer.plants]
    slots = np.dot(counts, capitals) / time_step

    use = slots / capacity
    idle = max(1.0 - use, 0.0)

    losses = expectation.epc_idle_loss.at[idx]
    kept = expectation.epc_kept[idx] - np.dot(losses, sector.split_idle(idle))
    investment = expectation.epc_investment[idx]

    expectation.epc_capacity[idx + 1 :] = kept * capacity + time_step * investment
    producer.results.epc_utilization[idx] = use
