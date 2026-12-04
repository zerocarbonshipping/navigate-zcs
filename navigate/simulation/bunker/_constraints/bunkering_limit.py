# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Update the constraints that what the vessels bunker at a port fits its limit."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

from navigate.simulation.bunker._build import get_constraint

if TYPE_CHECKING:
    from navigate.core.nodes.port import Port
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm


def update_bunkering_limit_constraints(alg: BunkerAlgorithm) -> None:
    r"""
    Update the constraints that what the vessels bunker at a port fits its limit.

    For each port q and fuel f the port sells under a finite bunkering limit L:

        \sum_v n_v \sum_{p at q} b_{v,p,f} <= L_{q,f}

    where n is the number of vessels of type v and b the fuel mass one vessel bunkers
    at stop p, over the stops of its route at the port, in t/year. The constraint is
    priced: minus its dual, zero or more, is the rent of the limit, the saving from a
    ton more of it, which the vessels bunkering at the port pay on top of the fuel's
    price (calculate_bunker_prices). Where the limit and the balance of a fuel from
    producers bind only together, only the sum of their prices is determined. The
    selection moves each by the larger of its right-hand side and one ton
    (_selection.py, Duals): a limit above one ton a year moves by more than the
    balance, which then carries the whole price; at one ton a year or less both move
    by one ton, and which of the two carries it is the solver's choice.

    Parameters
    ----------
    alg
        The algorithm instance.
    """
    rows = alg.bunkering_limit
    model = alg.model

    for port_name, port in alg.ports.items():
        limits = port.expectation.bunkering_limit

        for f in alg.fuels:
            if not is_limited(port, f, alg.idx):
                continue

            key = (port_name, f)
            constraint = get_constraint(
                alg, rows, key, "<=", "bunkering_limit", priced=True
            )
            model.set_rhs(constraint, limits[f][alg.idx])

    for (v, p, f), bunker in alg.bunker.items():
        port = alg.vessels[v].route.ports[p]
        key = (port.name, f)

        if key in rows:
            model.set_coefficient(rows[key], bunker, alg.counts[v])


def is_limited(port: Port, fuel_name: str, idx: int) -> bool:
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
