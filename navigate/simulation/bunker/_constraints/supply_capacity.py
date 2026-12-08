# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Update the constraints that each tier of a fuel's supply fits its capacity."""

from __future__ import annotations

from typing import TYPE_CHECKING

from navigate.simulation.bunker._build import get_constraint

if TYPE_CHECKING:
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm


def update_supply_capacity_constraints(alg: BunkerAlgorithm) -> None:
    r"""
    Update the constraints that each tier of a fuel's supply fits its capacity.

    For each fuel f from producers and tier k of its supply:

        s_{f,k} <= S_{f,k}

    where s is the fuel the tier supplies to the market and S its capacity, the
    production of the plants of one type a producer decided at one time-step, in
    service or in the pipeline, in t/year. A tier the time-step does not have has a
    capacity of zero. The bunker does not read the dual of the constraint.

    Parameters
    ----------
    alg
        The algorithm instance.
    """
    rows = alg.supply_capacity
    model = alg.model

    for key, supply in alg.supply.items():
        f, k = key
        capacities = alg.produced_fuels[f].expectation.supply_capacity[alg.idx]
        capacity = capacities[k] if k < capacities.size else 0.0

        constraint = get_constraint(alg, rows, key, "<=", "supply_capacity")
        model.set_rhs(constraint, capacity)
        model.set_coefficient(constraint, supply, 1.0)
