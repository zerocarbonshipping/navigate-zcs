# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Add the constraints that the vessels bunker no more of a fuel than its market."""

from __future__ import annotations

from typing import TYPE_CHECKING

from navigate.simulation.bunker._build import add_constraint

if TYPE_CHECKING:
    from navigate.simulation.bunker._year_block import YearBlock
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm


def add_fuel_balance_constraints(alg: BunkerAlgorithm, block: YearBlock) -> None:
    r"""
    Add the constraints that the vessels bunker no more of a fuel than is supplied.

    For each fuel f from producers:

        \sum_v n_v \sum_p b_{v,p,f} - \sum_k s_{f,k} - \sum_{g,u,h} \psi_{g,u,h,j} <= 0

    where n is the number of vessels of type v, b the fuel mass one vessel bunkers at
    stop p, s the supply of tier k (supply_capacity) and \psi the output in the year
    j of the plants of type u that producer g ordered at step h, over the plant types
    making f (output_capacity, ``_orders``), all in t/year. Every vessel type at
    every port selling the fuel bunkers from this one market, so a scarce fuel goes
    to the vessels that value it most. A fuel with neither tiers nor orders has the
    constraint too, so that none of it is bunkered. It is ``<=`` and not ``==``, as
    the market may leave supply unsold: its price is never negative.

    Minus its annual dual is the market price of the fuel, in currency/t, which the
    vessels pay on top of the port's charges (calculate_bunker_prices). Where the
    price is an interval (``Model.dual``), its low end is the saving from a ton more
    supply: the cost of the tier or output in use where that one is not used up;
    otherwise the larger of the dearest cost in use and what a ton saves the vessel
    that would bunker it next, on its other fuels and its compliance, less the
    handling cost and levies that vessel pays on the ton at its port, which the cost
    of its bunker variable carries (_objectives.py). The high end is what a ton less
    supply would cost: the smaller of the cost of the cheapest tier or output not in
    use and what the last ton bunkered saves the vessel that bunkers it, less the
    same. So a fuel no vessel bunkers is priced anywhere from what its first ton
    would save, less the same, or zero where that is not positive, up to the cost of
    its cheapest tier. Where a ton more in the year takes an order of more plants,
    the price carries their capital charge, spread over the years they run by the
    prices there (``_orders``).

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The year block.
    """
    rows = block.fuel_balance
    model = alg.model

    for f in alg.produced_fuels:
        constraint = add_constraint(alg, block, rows, f, "<=", "fuel_balance")
        model.set_rhs(constraint, 0.0)

    for (v, _, f), bunker in block.bunker.items():
        if f in rows:
            model.set_coefficient(rows[f], bunker, block.counts[v])

    for (f, _), supply in block.supply.items():
        model.set_coefficient(rows[f], supply, -1.0)

    for running in block.running_orders:
        output = block.output[running.output_key]
        model.set_coefficient(rows[running.plant.fuel.name], output, -1.0)
