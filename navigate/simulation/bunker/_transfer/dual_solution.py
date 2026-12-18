# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
Transfer the energy, shore-power and allowance prices, and the energy delivered.

The energy delivered goes to the expected bunkering's expectations, and the energy
burnt above a row's need to the results of the bunkering of the fleet as it stands.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, NamedTuple

import numpy as np

from navigate.core.enum_ import BunkerScopeID
from navigate.simulation.bunker._allowance import get_allowance_per_cargo_mile
from navigate.simulation.bunker._block_weights import get_period_dual
from navigate.simulation.bunker._solver import evaluate
from navigate.util import calculate_total_tolerance, subtract

if TYPE_CHECKING:
    from navigate.simulation.bunker._date_block import DateBlock
    from navigate.simulation.bunker._solver import Constraint
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm
    from navigate.util.types_ import FloatArray


@dataclass(frozen=True)
class EnergyRow:
    """
    An energy-conservation row of a vessel type, its window and its solution's paths.

    The row holds the energy of the type's vessels, a vessel's share of it the row's
    over the count. The window is read, and the paths are written, at the index of
    the row's date: the price and a vessel's energy delivered on the vessel's
    expectation, and a vessel's energy burnt above the need on its results.
    """

    constraint: Constraint
    block: DateBlock
    count: float
    window: FloatArray
    prices: FloatArray
    delivered: FloatArray
    overburned: FloatArray


class RowSolution(NamedTuple):
    """An energy-conservation row and what it needs and delivers at the solution."""

    row: EnergyRow
    need: float
    delivered: float


def calculate_row_solutions(
    alg: BunkerAlgorithm, block: DateBlock
) -> list[RowSolution]:
    """
    Calculate the energy the energy-conservation rows of a year need and deliver.

    The energy is that of the vessel type's vessels at the solution: what a row
    needs (``_calculate_need_at_solution``), and what fuel and shore power deliver
    in it (``_calculate_delivered``). The transfers read these, so each row's moved
    work is evaluated once, and only for the rows a transfer reads: every row in the
    expected scope, which transfers each row's price and energy delivered, and in
    the existing scope only a row with a window, the only one that can burn above
    its need.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The date block.

    Returns
    -------
    list[RowSolution]
        Each energy row of the block a transfer reads, sea rows first, with the
        energy it needs and delivers, in GJ/year.
    """
    is_existing = alg.scope == BunkerScopeID.EXISTING
    solutions = []

    for row in _list_energy_rows(block):
        if is_existing and not _has_window(row):
            continue

        need = _calculate_need_at_solution(alg, row)
        delivered = _calculate_delivered(alg, row, need)

        solutions.append(RowSolution(row, need, delivered))

    return solutions


def transfer_dual_solution(
    alg: BunkerAlgorithm, block: DateBlock, solutions: list[RowSolution]
) -> None:
    """
    Transfer the energy, shore-power and allowance prices, and the energy delivered.

    The energy price is the annual dual of the energy-conservation row: the change
    of the block's cost a year per GJ more demand. A row that delivers no energy is
    priced again after the transfer (``transfer_energy_prices_without_demand``). The
    row holds the energy of the vessel type's vessels, so its dual is the price of a
    GJ, whatever their count.

    The energy delivered to a vessel is its share of what fuel and shore power cover
    in the row: the energy the row needs at the solution, and what a row with a
    window burns above it (``calculate_row_solutions``).

    The price of a shore-power limit is the annual dual of its row: the change of
    the cost per GJ the limit rises by. It is zero or negative, and zero at a stop
    where the vessel has no such row, as it cannot draw shore power there.

    The price of the allowance a cargo-mile on each leg earns, actual and nominal,
    sums the annual duals of the rows holding the vessel's terms against its
    allowances, times what the cargo-mile earns under each regulation
    (``_transfer_allowance_prices``). It is zero or negative.

    A vessel type the block holds is marked as held there. One outside it gets
    nothing: its prices and energies at the date stay zero, and its mark unset, as
    ``reset_expected_bunkering`` left them.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The date block.
    solutions
        The block's energy rows at the solution (``calculate_row_solutions``).
    """
    if alg.scope != BunkerScopeID.EXPECTED:
        return

    idx = block.idx

    for row, _, delivered in solutions:
        dual = get_period_dual(alg, block, row.constraint)

        row.prices[idx] = dual
        row.delivered[idx] = delivered / row.count

    limits = block.shore_power_limit

    for v, vessel in block.vessels.items():
        expectation = vessel.expectation
        expectation.in_expected_bunkering[idx] = True

        for p in vessel.route.get_stops():
            limit = limits.get((v, p))
            dual = 0.0 if limit is None else get_period_dual(alg, block, limit)
            expectation.shore_power_limit_pi_port[p][idx] = dual

    _transfer_allowance_prices(alg, block)


def transfer_overburned_energy(
    alg: BunkerAlgorithm, block: DateBlock, solutions: list[RowSolution]
) -> None:
    """
    Transfer the energy each vessel burnt above the need of its energy rows.

    A row with a window may burn above its need, up to the window: it burns above
    its need what it delivered beyond its need at the solution
    (``calculate_row_solutions``), or beyond nothing where that need lies below
    zero, none within the tolerance of the type's total (``calculate_total_tolerance``
    in navigate.util). A row without a window burns its need, so the existing scope's
    solutions hold only the rows with one. A vessel burns its share of the row's,
    summed per energy demand type over its legs and port calls, for the bunkering of
    the fleet as it stands, which writes the results.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The date block.
    solutions
        The block's energy rows at the solution (``calculate_row_solutions``).
    """
    if alg.scope != BunkerScopeID.EXISTING:
        return

    idx = block.idx

    for row, need, delivered in solutions:
        tolerance = calculate_total_tolerance(alg.options.solution_tolerance, row.count)
        overburned = subtract(delivered, max(need, 0.0), tolerance=tolerance)

        row.overburned[idx] += float(overburned) / row.count


def _list_energy_rows(block: DateBlock) -> list[EnergyRow]:
    """
    List the energy-conservation rows of a year, sea rows first.

    Parameters
    ----------
    block
        The date block.

    Returns
    -------
    list[EnergyRow]
        Each row with its date, its vessel type's count, its window and the paths
        of its price, energy delivered and energy burnt above its need.
    """
    rows = []

    # the sea rows are keyed by a leg's stops, the expectation by its route position
    leg_positions: dict[str, dict[tuple[int, int], int]] = {}

    for v, vessel in block.vessels.items():
        legs = vessel.route.get_legs()
        leg_positions[v] = {(i, e): leg for leg, (i, e) in enumerate(legs)}

    for (v, i, e, demand_type), constraint in block.energy_conservation_sea.items():
        vessel = block.vessels[v]
        expectation = vessel.expectation
        leg = leg_positions[v][i, e]
        count = block.counts[v]
        window = expectation.energy_window_sea[demand_type][leg]
        prices = expectation.energy_conservation_pi_sea[demand_type][leg]
        delivered = expectation.energy_delivered_sea[demand_type][leg]
        overburned = vessel.results.overburned_energy[demand_type]

        rows.append(
            EnergyRow(constraint, block, count, window, prices, delivered, overburned)
        )

    for (v, p, demand_type), constraint in block.energy_conservation_port.items():
        vessel = block.vessels[v]
        expectation = vessel.expectation
        count = block.counts[v]
        window = expectation.energy_window_port[demand_type][p]
        prices = expectation.energy_conservation_pi_port[demand_type][p]
        delivered = expectation.energy_delivered_port[demand_type][p]
        overburned = vessel.results.overburned_energy[demand_type]

        rows.append(
            EnergyRow(constraint, block, count, window, prices, delivered, overburned)
        )

    return rows


def _calculate_need_at_solution(alg: BunkerAlgorithm, row: EnergyRow) -> float:
    """
    Calculate the energy an energy-conservation row needs at the solution.

    The moved work's terms stand on the left-hand side beside the fuel and shore
    power, so the row needs its right-hand side, the need of the type's vessels at
    the operating point, less the terms' value; a row without moved work needs its
    right-hand side.

    Parameters
    ----------
    alg
        The algorithm instance.
    row
        The energy-conservation row.

    Returns
    -------
    float
        Energy the row needs, in GJ/year.
    """
    rhs = alg.model.rhs(row.constraint)
    terms = row.block.moved_work_energy_terms.get(row.constraint)

    if terms is None:
        return rhs

    return rhs - evaluate(alg.model, terms)


def _has_window(row: EnergyRow) -> bool:
    """Check whether an energy-conservation row may burn above its need."""
    return bool(row.window[row.block.idx] != 0.0)


def _calculate_delivered(alg: BunkerAlgorithm, row: EnergyRow, need: float) -> float:
    """
    Calculate the energy fuel and shore power delivered in an energy-conservation row.

    A row without a window, an equality, delivers what it needs at the solution. A
    row with one delivers that and what it burns above its need: the excess of its
    activity over its right-hand side, none within the tolerance of the type's
    total (``calculate_total_tolerance`` in navigate.util).

    Parameters
    ----------
    alg
        The algorithm instance.
    row
        The energy-conservation row.
    need
        Energy the row needs at the solution (``_calculate_need_at_solution``), in
        GJ/year.

    Returns
    -------
    float
        Energy delivered in the row, in GJ/year.
    """
    if not _has_window(row):
        return need

    model = alg.model
    rhs = model.rhs(row.constraint)
    activity = model.activity(row.constraint)
    tolerance = calculate_total_tolerance(alg.options.solution_tolerance, row.count)

    # the need plus the excess, not the activity less the moved work's terms: a row
    # at its need then delivers that need to the bit, free of the solver's noise in
    # its activity, as a row without a window does
    excess = subtract(activity, rhs, tolerance=tolerance)
    return need + float(excess)


def _transfer_allowance_prices(alg: BunkerAlgorithm, block: DateBlock) -> None:
    r"""
    Transfer the allowance prices of a cargo-mile on each leg, actual and nominal.

    The term of a vessel type's vessels under a regulation is held against their
    allowance in one row: its INDIVIDUAL threshold row, T - w <= n R, or in a
    FLEXIBLE pool the definition of its pooled term, \sum_t \phi_t k_t z_t - T = 0.
    In either, the right-hand side rising by a unit is the vessels earning a unit
    more allowance: n R rises in the first, T falls in the second. The row's annual
    dual, \pi_r, is then the change of the block's cost a year per unit of allowance
    earned, zero or negative. The prices of an actual and a nominal cargo-mile on
    leg l sum over the vessel's rows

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
        The date block.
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

            pi = get_period_dual(alg, block, row)
            a, a_nominal = get_allowance_per_cargo_mile(vessel, regulation, idx)

            prices += pi * a
            prices_nominal += pi * a_nominal

        expectation = vessel.expectation
        expectation.allowance_pi_leg.at[idx] = prices
        expectation.allowance_pi_leg_nominal.at[idx] = prices_nominal
