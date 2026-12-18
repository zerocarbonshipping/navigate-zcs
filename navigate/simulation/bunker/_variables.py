# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Add the vessel, fuel-market, EPC and regulation variables of the LP."""

from __future__ import annotations

from typing import TYPE_CHECKING

from navigate.core.enum_ import BunkerScopeID
from navigate.simulation.bunker._build import add_variable
from navigate.simulation.bunker._constraints.regulation_threshold_flexibility import (
    is_pooled,
)
from navigate.simulation.bunker._constraints.shore_power_limit import (
    can_draw_shore_power,
)
from navigate.simulation.bunker._epc import iterate_epc_sectors
from navigate.simulation.bunker._moved_work import get_moved_bins
from navigate.simulation.bunker._orders import is_orderable, list_running_orders

if TYPE_CHECKING:
    from navigate.core.nodes.plant import Plant
    from navigate.core.nodes.producer import Producer
    from navigate.core.nodes.vessel import Vessel
    from navigate.simulation.bunker._date_block import DateBlock
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm


def add_vessel_variables(
    alg: BunkerAlgorithm, block: DateBlock, vessel: Vessel
) -> None:
    """
    Add the LP variables of a vessel type, each the total of its vessels.

    The docstrings of the package write them with the letters of ``_vessel_totals``.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The date block.
    vessel
        Vessel whose variables are added.
    """
    v = vessel.name
    route = vessel.route
    legs = route.get_legs()
    stops = route.get_stops()
    fuels_per_converter = vessel.fuels_per_converter

    for p in stops:
        for f in vessel.usable_fuels:
            if _can_bunker(vessel, p, f, block.idx):
                add_variable(alg, block, block.bunker, (v, p, f), "bunker", route)

    for c, fuels in fuels_per_converter.items():
        for f in fuels:
            for leg in legs:
                add_variable(
                    alg, block, block.spend_sea, (v, c, f, *leg), "spend_sea", route
                )

    # only the converters serving port energy demands spend in port
    for c, fuels in vessel.fuels_per_port_converter.items():
        for f in fuels:
            for p in stops:
                add_variable(
                    alg, block, block.spend_port, (v, c, f, p), "spend_port", route
                )

    for p in route.get_tank_stops():
        for f in vessel.usable_fuels:
            add_variable(alg, block, block.mass_tank, (v, p, f), "mass_tank", route)

    for p in stops:
        if can_draw_shore_power(vessel, p, block.idx):
            add_variable(alg, block, block.shore_power, (v, p), "shore_power", route)

    bins = vessel.expectation.speed_bins

    if bins is not None:
        for k in get_moved_bins(bins, block.idx):
            add_variable(alg, block, block.moved_work, (v, k), "moved_work")


def add_market_variables(alg: BunkerAlgorithm, block: DateBlock) -> None:
    """
    Add the supply, order and output variables of the fuel markets.

    A fuel from producers has a supply variable per tier of its supply. In the
    expected scope, a producer also has an order variable per plant type it can
    order at the block's step, with a site-order variable per site tier of a type
    that has site tiers, and an output variable per order of the step or an earlier
    one whose plants run at the block's date (``_orders``). The existing scope has
    neither: a time-step being realised is supplied by the plants that exist.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The date block.
    """
    for f, fuel in alg.produced_fuels.items():
        tiers = fuel.expectation.supply_capacity[block.idx].size

        for k in range(tiers):
            add_variable(alg, block, block.supply, (f, k), "supply")

    if alg.scope != BunkerScopeID.EXPECTED:
        return

    for producer in alg.producers.values():
        for plant in producer.plants:
            if is_orderable(producer, plant, block.idx, alg.held.steps):
                _add_order_variables(alg, block, producer, plant)

    block.running_orders = list_running_orders(alg.producers, alg.blocks, block)

    for running in block.running_orders:
        add_variable(alg, block, block.output, running.output_key, "output")


def add_epc_variables(alg: BunkerAlgorithm, block: DateBlock) -> None:
    """
    Add a year's EPC capacity, investment, slot and idle columns of each producer.

    A producer with an EPC sector at the block's step has a slot column per
    utilization tier, and a capacity column but at the LP's own step, whose capacity
    is held (``_epc``). Before its last step it also has an idle column per idle
    band and, where it can grow, an investment column.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The date block.
    """
    first = alg.blocks[0]

    for producer, layout in iterate_epc_sectors(alg, block):
        name = producer.name
        sector = layout.sector

        if block is not first:
            add_variable(alg, block, block.epc_capacity, name, "epc_capacity")

        for tier in range(sector.tiers):
            add_variable(alg, block, block.epc_slots, (name, tier), "epc_slots")

        if not layout.carries_on(block.idx):
            continue

        for band in range(len(sector.idle_shares)):
            add_variable(alg, block, block.epc_idle, (name, band), "epc_idle")

        if sector.maximum_growth > 0.0:
            add_variable(alg, block, block.epc_investment, name, "epc_investment")


def add_regulation_variables(alg: BunkerAlgorithm, block: DateBlock) -> None:
    """
    Add the regulation variables.

    A regulation has a remedial factor per policed vessel or per pool. A FLEXIBLE
    one also has the term of each vessel it pools, a free variable, as the term of
    a vessel below an INTENSITY threshold is negative
    (regulation_threshold_flexibility).

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The date block.
    """
    individual = block.remedial_factor_individual
    flexibility = block.remedial_factor_flexibility
    pooled_terms = block.pooled_term

    for key in block.regulation_rhs_individual:
        add_variable(alg, block, individual, key, "remedial_factor_individual")

    for key in block.regulation_rhs_flexibility:
        add_variable(alg, block, flexibility, key, "remedial_factor_flexibility")

    for r in block.regulation_rhs_flexibility:
        for v in block.vessels:
            if is_pooled(alg, block, r, v):
                add_variable(alg, block, pooled_terms, (r, v), "pooled_term", free=True)


def _can_bunker(vessel: Vessel, p: int, f: str, idx: int) -> bool:
    """
    Check whether a vessel can bunker a fuel at a stop of its route.

    It can where it can use the fuel and the port sells it at the time-step: it
    allows bunkering of the fuel and, for a fuel from producers, a producer exports
    it there.

    Parameters
    ----------
    vessel
        Vessel calling at the port.
    p
        Stop index of the port on the vessel's route.
    f
        Name of the fuel.
    idx
        Time-step index the port's sales are read at.

    Returns
    -------
    bool
        True if the vessel can use the fuel and the port sells it.
    """
    port = vessel.route.ports[p]

    return f in vessel.usable_fuels and bool(port.expectation.on_sale[f][idx])


def _add_order_variables(
    alg: BunkerAlgorithm, block: DateBlock, producer: Producer, plant: Plant
) -> None:
    """Add the order of a plant type by a producer, with its site orders."""
    key = (producer.name, plant.name)
    add_variable(alg, block, block.order, key, "order")

    if not plant.has_site_tiers:
        return

    for tier in range(len(plant.site_capacity)):
        add_variable(alg, block, block.site_order, (*key, tier), "site_order")
