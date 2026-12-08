# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Add the constraints that what the vessels bunker at a port fits its limit."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

from navigate.simulation.bunker._build import add_constraint

if TYPE_CHECKING:
    from navigate.core.nodes.port import Port
    from navigate.simulation.bunker._year_block import YearBlock
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm


def add_bunkering_limit_constraints(alg: BunkerAlgorithm, block: YearBlock) -> None:
    r"""
    Add the constraints that what the vessels bunker at a port fits its limit.

    For each port q and fuel f the port sells under a finite bunkering limit L:

        \sum_v n_v \sum_{p at q} b_{v,p,f} <= L_{q,f}

    where n is the number of vessels of type v and b the fuel mass one vessel bunkers
    at stop p, over the stops of its route at the port, in t/year. Minus its dual,
    zero or more, is the rent of the limit, the saving per ton more of it, which the
    vessels bunkering at the port pay on top of the fuel's price
    (calculate_bunker_prices). Where the limit and the balance of a fuel from
    producers bind only together, only the sum of their prices is determined, and
    how it splits between the two is the solver's choice.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The year block.
    """
    rows = block.bunkering_limit
    model = alg.model

    for port_name, port in alg.ports.items():
        limits = port.expectation.bunkering_limit

        for f in alg.fuels:
            if not _is_limited(port, f, block.idx):
                continue

            key = (port_name, f)
            constraint = add_constraint(alg, block, rows, key, "<=", "bunkering_limit")
            model.set_rhs(constraint, limits[f][block.idx])

    for (v, p, f), bunker in block.bunker.items():
        port = block.vessels[v].route.ports[p]
        key = (port.name, f)

        if key in rows:
            model.set_coefficient(rows[key], bunker, block.counts[v])


def _is_limited(port: Port, fuel_name: str, idx: int) -> bool:
    """
    Check whether a port sells a fuel under a finite bunkering limit.

    Parameters
    ----------
    port
        The port.
    fuel_name
        Name of the fuel.
    idx
        Time-step index the sales and the limit are read at.

    Returns
    -------
    bool
        True if the port sells the fuel and its limit on it is finite.
    """
    expectation = port.expectation
    limit = expectation.bunkering_limit[fuel_name][idx]

    return bool(expectation.on_sale[fuel_name][idx]) and math.isfinite(limit)
