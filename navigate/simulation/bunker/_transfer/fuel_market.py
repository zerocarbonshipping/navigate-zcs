# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Transfer what the LP left of the fuel markets' supply and of the port limits."""

from __future__ import annotations

from typing import TYPE_CHECKING

from navigate.core.enum_ import BunkerScopeID
from navigate.util import subtract

if TYPE_CHECKING:
    from navigate.simulation.bunker._year_block import YearBlock
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm


def transfer_fuel_market(alg: BunkerAlgorithm, block: YearBlock) -> None:
    """
    Transfer the supply and the bunkering limits the vessels left spare.

    Only the existing scope transfers them: the fleets' fuel conversions read what
    the step's own bunkering left. The expected scope's orders are transferred
    apart (``transfer_orders``).

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The year block.
    """
    if alg.scope != BunkerScopeID.EXISTING:
        return

    _transfer_spare_supply(alg, block)
    _transfer_spare_bunkering_limits(alg, block)


def _transfer_spare_supply(alg: BunkerAlgorithm, block: YearBlock) -> None:
    """
    Write the supply of each fuel from producers the vessels left unbunkered.

    Where the supply is used up, the balance and capacity rows make the capacity and
    the bunkered fuel equal to the noise of each variable in them, times its
    coefficient: the vessel count of a bunker variable, one for a supply variable.
    """
    tolerance = alg.options.solution_tolerance

    bunkered = dict.fromkeys(alg.produced_fuels, 0.0)
    counts = dict.fromkeys(alg.produced_fuels, 0.0)

    for (v, _, f), bunker in block.bunker.items():
        if f not in bunkered:
            continue

        count = block.counts[v]
        bunkered[f] += count * alg.model.value(bunker)
        counts[f] += count

    for f, fuel in alg.produced_fuels.items():
        capacities = fuel.expectation.supply_capacity[block.idx]
        noise = tolerance * (counts[f] + capacities.size)

        spare = subtract(capacities.sum(), bunkered[f], tolerance=noise)
        fuel.expectation.spare_supply[block.idx] = max(float(spare), 0.0)


def _transfer_spare_bunkering_limits(alg: BunkerAlgorithm, block: YearBlock) -> None:
    """
    Write what the vessels left of each port's finite bunkering limit of a fuel.

    Where the limit binds, its row makes the limit and the bunkered fuel equal to
    the noise of each bunker variable in it, times its vessel count.
    """
    tolerance = alg.options.solution_tolerance

    bunkered = dict.fromkeys(block.bunkering_limit, 0.0)
    counts = dict.fromkeys(block.bunkering_limit, 0.0)

    for (v, p, f), bunker in block.bunker.items():
        key = (block.vessels[v].route.ports[p].name, f)
        if key not in bunkered:
            continue

        count = block.counts[v]
        bunkered[key] += count * alg.model.value(bunker)
        counts[key] += count

    for key, constraint in block.bunkering_limit.items():
        port_name, f = key
        limit = alg.model.rhs(constraint)
        noise = tolerance * counts[key]

        spare = subtract(limit, bunkered[key], tolerance=noise)
        expectation = alg.ports[port_name].expectation
        expectation.spare_bunkering_limit[f][block.idx] = max(float(spare), 0.0)
