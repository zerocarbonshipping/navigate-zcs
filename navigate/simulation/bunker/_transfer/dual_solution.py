# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Transfer the energy, shore-power and allowance prices, and the energy delivered."""

from __future__ import annotations

from typing import TYPE_CHECKING, NamedTuple

import numpy as np

from navigate.core.enum_ import BunkerScopeID
from navigate.simulation.bunker._allowance import get_allowance_per_cargo_mile
from navigate.simulation.bunker._solver import evaluate
from navigate.simulation.bunker._year_weights import get_annual_dual

if TYPE_CHECKING:
    from navigate.simulation.bunker._solver import Constraint
    from navigate.simulation.bunker._year_block import YearBlock
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm
    from navigate.util.types_ import FloatArray


class EnergyRow(NamedTuple):
    """
    An energy-conservation row of a vessel, with the paths its solution goes to.

    The paths are written at the index of the row's year.
    """

    constraint: Constraint
    block: YearBlock
    vessel_count: float
    prices: FloatArray
    delivered: FloatArray


def transfer_dual_solution(alg: BunkerAlgorithm, block: YearBlock) -> None:
    """
    Transfer the energy, shore-power and allowance prices, and the energy delivered.

    The energy price is the annual dual of the energy-conservation row: the change
    of the year's cost per GJ more demand. A row that delivers no energy is priced
    again after the transfer (``transfer_energy_prices_without_demand``). The
    objective scales each vessel's terms by its number of vessels, so the annual
    dual divided by that number is the price per vessel.

    The energy delivered is what fuel and shore power cover in the row, per vessel:
    its right-hand side, the operating point's energy demand, changed by the work
    the vessel type moved to its speed bins (``_moved_work``).

    The price of a shore-power limit is the dual of its row, divided likewise: the
    change of the cost per GJ the limit rises by. It is zero or negative, and zero
    at a stop where the vessel has no such row, as it cannot draw shore power there.

    The price of the allowance a cargo-mile on each leg earns, actual and nominal,
    sums the duals of the rows holding the vessel's terms against its allowances,
    divided likewise, times what the cargo-mile earns under each regulation
    (``_transfer_allowance_prices``). It is zero or negative.

    A vessel type outside the year's block gets nothing: its prices and energies at
    the year stay zero, as ``reset_expected_bunkering`` left them.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The year block.
    """
    if alg.scope != BunkerScopeID.EXPECTED:
        return

    idx = block.idx

    for row in list_energy_rows(block):
        dual = get_annual_dual(alg, block, row.constraint)

        row.prices[idx] = dual / row.vessel_count
        row.delivered[idx] = _calculate_delivered(alg, block, row.constraint)

    limits = block.shore_power_limit

    for v, vessel in block.vessels.items():
        expectation = vessel.expectation

        for p in vessel.route.get_stops():
            limit = limits.get((v, p))
            dual = 0.0 if limit is None else get_annual_dual(alg, block, limit)
            expectation.shore_power_limit_pi_port[p][idx] = dual / block.counts[v]

    _transfer_allowance_prices(alg, block)


def list_energy_rows(block: YearBlock) -> list[EnergyRow]:
    """
    List the energy-conservation rows of a year, sea rows first.

    Parameters
    ----------
    block
        The year block.

    Returns
    -------
    list[EnergyRow]
        Each row with its year, its vessel's count and the paths of its price and
        energy delivered.
    """
    rows = []

    # the sea rows are keyed by a leg's stops, the expectation by its route position
    leg_positions: dict[str, dict[tuple[int, int], int]] = {}

    for v, vessel in block.vessels.items():
        legs = vessel.route.get_legs()
        leg_positions[v] = {(i, e): leg for leg, (i, e) in enumerate(legs)}

    for (v, i, e, demand_type), constraint in block.energy_conservation_sea.items():
        expectation = block.vessels[v].expectation
        leg = leg_positions[v][i, e]
        prices = expectation.energy_conservation_pi_sea[demand_type][leg]
        delivered = expectation.energy_delivered_sea[demand_type][leg]

        rows.append(EnergyRow(constraint, block, block.counts[v], prices, delivered))

    for (v, p, demand_type), constraint in block.energy_conservation_port.items():
        expectation = block.vessels[v].expectation
        prices = expectation.energy_conservation_pi_port[demand_type][p]
        delivered = expectation.energy_delivered_port[demand_type][p]

        rows.append(EnergyRow(constraint, block, block.counts[v], prices, delivered))

    return rows


def _calculate_delivered(
    alg: BunkerAlgorithm, block: YearBlock, constraint: Constraint
) -> float:
    """
    Calculate the energy fuel and shore power delivered in an energy-conservation row.

    The moved work's terms stand on the left-hand side beside the fuel and shore
    power, so these deliver the right-hand side less the terms' value; a row
    without moved work delivers its right-hand side.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The year block.
    constraint
        The energy-conservation row.

    Returns
    -------
    float
        Energy delivered, in GJ/year.
    """
    rhs = alg.model.rhs(constraint)
    terms = block.moved_work_energy_terms.get(constraint)

    if terms is None:
        return rhs

    return rhs - evaluate(alg.model, terms)


def _transfer_allowance_prices(alg: BunkerAlgorithm, block: YearBlock) -> None:
    r"""
    Transfer the allowance prices of a cargo-mile on each leg, actual and nominal.

    A vessel's term under a regulation is held against its allowance in one row: its
    INDIVIDUAL threshold row, T - w <= R, or in a FLEXIBLE pool the definition of
    its pooled term, \sum_t \phi_t k_t z_t - T = 0. In either, the right-hand side
    rising by a unit is the vessel earning a unit more allowance: R rises in the
    first, T falls in the second. The row's annual dual divided by the number of
    vessels, \pi_r, is then the change of the year's cost per unit of allowance a
    vessel earns, zero or negative. The prices of an actual and a nominal cargo-mile
    on leg l sum over the vessel's rows

        \pi_l = \sum_r \pi_r a_{r,l}
        \pi'_l = \sum_r \pi_r a'_{r,l}

    with a_{r,l} and a'_{r,l} the allowance an actual and a nominal cargo-mile on
    the leg earns under regulation r (``get_allowance_per_cargo_mile``). They are
    zero where no row holds the vessel, and where the regulations' measures count no
    cargo-miles.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The year block.
    """
    idx = block.idx
    rows = block.regulation_threshold_individual | block.pooled_term_definition

    for v, vessel in block.vessels.items():
        legs = len(vessel.route.get_legs())
        prices = np.zeros(legs)
        prices_nominal = np.zeros(legs)

        for r, regulation in alg.active_regulations.items():
            row = rows.get((r, v))
            if row is None:
                continue

            pi = get_annual_dual(alg, block, row) / block.counts[v]
            a, a_nominal = get_allowance_per_cargo_mile(vessel, regulation, idx)

            prices += pi * a
            prices_nominal += pi * a_nominal

        expectation = vessel.expectation
        expectation.allowance_pi_leg.at[idx] = prices
        expectation.allowance_pi_leg_nominal.at[idx] = prices_nominal
