# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Add the constraints that each tier of a fuel's supply fits its capacity."""

from __future__ import annotations

from typing import TYPE_CHECKING

from navigate.simulation.bunker._build import add_constraint

if TYPE_CHECKING:
    from navigate.simulation.bunker._year_block import YearBlock
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm


def add_supply_capacity_constraints(alg: BunkerAlgorithm, block: YearBlock) -> None:
    r"""
    Add the constraints that each tier of a fuel's supply fits its capacity.

    For each fuel f from producers and tier k of its supply:

        s_{f,k} <= S_{f,k}

    where s is the fuel the tier supplies to the market and S its capacity, the
    production of the plants of one type a producer decided at one time-step, in
    service or in the pipeline, in t/year.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The year block.
    """
    rows = block.supply_capacity
    model = alg.model

    for key, supply in block.supply.items():
        f, k = key
        capacities = alg.produced_fuels[f].expectation.supply_capacity[block.idx]

        constraint = add_constraint(alg, block, rows, key, "<=", "supply_capacity")
        model.set_rhs(constraint, capacities[k])
        model.set_coefficient(constraint, supply, 1.0)
