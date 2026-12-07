# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Add the vessel, fuel-market and regulation variables of the LP."""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from navigate.core.enum_ import BunkerScopeID
from navigate.simulation.bunker._build import add_variable
from navigate.simulation.bunker._constraints.regulation_threshold_flexibility import (
    is_pooled,
)
from navigate.simulation.bunker._constraints.shore_power_limit import (
    can_draw_shore_power,
)
from navigate.simulation.bunker._moved_work import get_moved_bins

if TYPE_CHECKING:
    from navigate.core.nodes.vessel import Vessel
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm


def update_vessel_variables(alg: BunkerAlgorithm, vessel: Vessel) -> None:
    """
    Add the LP variables of a vessel that do not exist yet.

    Parameters
    ----------
    alg
        The algorithm instance.
    vessel
        Vessel whose variables are updated.
    """
    v = vessel.name
    route = vessel.route
    legs = route.get_legs()
    stops = route.get_stops()
    fuels_per_converter = vessel.fuels_per_converter

    for p in stops:
        for f in vessel.usable_fuels:
            if can_bunker(vessel, p, f, alg.idx):
                add_variable(alg, alg.bunker, (v, p, f), "bunker", route)
                add_variable(alg, alg.bunker_peak, (v, f), "bunker_peak")

    for c, fuels in fuels_per_converter.items():
        for f in fuels:
            for leg in legs:
                add_variable(alg, alg.spend_sea, (v, c, f, *leg), "spend_sea", route)

    # only the converters serving port energy demands spend in port
    for c, fuels in vessel.fuels_per_port_converter.items():
        for f in fuels:
            for p in stops:
                add_variable(alg, alg.spend_port, (v, c, f, p), "spend_port", route)

    for p in route.get_tank_stops():
        for f in vessel.usable_fuels:
            add_variable(alg, alg.mass_tank, (v, p, f), "mass_tank", route)

    for p in stops:
        if can_draw_shore_power(vessel, p, alg.idx):
            add_variable(alg, alg.shore_power, (v, p), "shore_power", route)

    bins = vessel.expectation.speed_bins

    if bins is not None:
        for k in get_moved_bins(bins):
            add_variable(alg, alg.moved_work, (v, k), "moved_work")


def update_market_variables(alg: BunkerAlgorithm) -> None:
    """
    Add the supply variables of the fuel markets that do not exist yet.

    A fuel from producers has a supply variable per tier of its supply, and in the
    expected scope an entry variable per plant type of a producer that offers it.
    The existing scope has no entry variables: a time-step being realised is
    supplied by the plants that exist.

    The variables stay once added, as the number of tiers and the entry offers
    change from one time-step to the next; a tier or offer missing at a time-step
    has a capacity of zero there (supply_capacity, entry_offer).

    Parameters
    ----------
    alg
        The algorithm instance.
    """
    for f, fuel in alg.produced_fuels.items():
        tiers = fuel.expectation.supply_capacity[alg.idx].size

        for k in range(tiers):
            add_variable(alg, alg.supply, (f, k), "supply")

    if alg.scope != BunkerScopeID.EXPECTED:
        return

    for producer in alg.producers.values():
        costs = producer.expectation.entry_cost

        for plant in producer.plants:
            if np.isfinite(costs[plant.name][alg.idx]):
                key = (producer.name, plant.name)
                add_variable(alg, alg.entry, key, "entry")


def update_regulation_variables(alg: BunkerAlgorithm) -> None:
    """
    Add the regulation variables that do not exist yet.

    A regulation has a remedial factor per policed vessel or per pool. A FLEXIBLE
    one also has the term of each vessel it pools, a free variable, as the term of
    a vessel below an INTENSITY threshold is negative
    (regulation_threshold_flexibility).

    Parameters
    ----------
    alg
        The algorithm instance.
    """
    individual = alg.remedial_factor_individual
    flexibility = alg.remedial_factor_flexibility
    pooled_terms = alg.pooled_term

    for key in alg.regulation_rhs_individual:
        add_variable(alg, individual, key, "remedial_factor_individual")

    for key in alg.regulation_rhs_flexibility:
        add_variable(alg, flexibility, key, "remedial_factor_flexibility")

    for r in alg.regulation_rhs_flexibility:
        for v in alg.vessels:
            if is_pooled(alg, r, v):
                add_variable(alg, pooled_terms, (r, v), "pooled_term", free=True)


def can_bunker(vessel: Vessel, p: int, f: str, idx: int) -> bool:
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
