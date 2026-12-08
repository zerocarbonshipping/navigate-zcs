# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Add the constraints that the plants of an order make no more than they can."""

from __future__ import annotations

from typing import TYPE_CHECKING

from navigate.simulation.bunker._build import add_constraint

if TYPE_CHECKING:
    from navigate.simulation.bunker._year_block import YearBlock
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm


def add_output_capacity_constraints(alg: BunkerAlgorithm, block: YearBlock) -> None:
    r"""
    Add the constraints that the plants of an order make no more than they can.

    For each order of plant type u by producer g at step h whose plants run in the
    year j (``_orders``):

        \psi_{g,u,h,j} - \theta_{u,h}(j) \xi_{g,u,h} <= 0

    where \psi is the output of the order's plants and \xi the capacity ordered, both
    in t/year, and \theta the share of the capacity running in the year. The row
    holds the order column of the block of step h, which is this block or an earlier
    one.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The year block.
    """
    rows = block.output_capacity
    model = alg.model

    for running in block.running_orders:
        key = running.output_key
        constraint = add_constraint(alg, block, rows, key, "<=", "output_capacity")

        model.set_rhs(constraint, 0.0)
        model.set_coefficient(constraint, block.output[key], 1.0)
        model.set_coefficient(constraint, running.order, -running.share)
