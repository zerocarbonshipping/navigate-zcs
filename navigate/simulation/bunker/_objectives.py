# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Set the objective coefficients of the vessel, market and regulation variables."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

import numpy as np

from navigate.core.enum_ import BunkerScopeID
from navigate.simulation.bunker._costs import (
    calculate_levy_cost,
    calculate_port_charge,
    calculate_shore_power_costs,
)
from navigate.simulation.bunker._moved_work import get_moved_work
from navigate.util import DAYS_PER_YEAR, subtract

if TYPE_CHECKING:
    from navigate.core.nodes.vessel import Vessel
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm

logger = logging.getLogger(__name__)


def update_vessel_objectives(alg: BunkerAlgorithm, vessel: Vessel) -> None:
    """
    Update the objective coefficients of a vessel's variables.

    Parameters
    ----------
    alg
        The algorithm instance.
    vessel
        Vessel whose objective coefficients are updated.
    """
    _update_bunker_costs(alg, vessel)
    _update_shore_power_costs(alg, vessel)
    _update_moved_work_costs(alg, vessel)


def update_market_objectives(alg: BunkerAlgorithm) -> None:
    """
    Update the objective coefficients of the fuel markets' supply variables.

    A supply variable is a total of the market, in t/year, at the cost of a ton of
    its tier or entry offer. A tier or offer missing at the time-step has a capacity
    of zero there, and a cost of zero.

    Parameters
    ----------
    alg
        The algorithm instance.
    """
    for (f, k), supply in alg.supply.items():
        costs = alg.produced_fuels[f].expectation.supply_cost[alg.idx]
        cost = costs[k] if k < costs.size else 0.0
        alg.model.set_cost(supply, cost)

    for (producer_name, plant_name), entry in alg.entry.items():
        expectation = alg.producers[producer_name].expectation
        cost = expectation.entry_cost[plant_name][alg.idx]
        alg.model.set_cost(entry, cost if np.isfinite(cost) else 0.0)


def update_regulation_objectives(alg: BunkerAlgorithm) -> None:
    """
    Update the objective coefficients of the regulations' remedial factors.

    Parameters
    ----------
    alg
        The algorithm instance.
    """
    for r, v in alg.regulation_rhs_individual:
        cost = alg.regulations[r].expectation.remedial_cost[alg.idx]
        remedial_factor = alg.remedial_factor_individual[r, v]
        alg.model.set_cost(remedial_factor, alg.counts[v] * cost)

    for r in alg.regulation_rhs_flexibility:
        cost = alg.regulations[r].expectation.remedial_cost[alg.idx]
        alg.model.set_cost(alg.remedial_factor_flexibility[r], cost)


def _update_bunker_costs(alg: BunkerAlgorithm, vessel: Vessel) -> None:
    """
    Set each bunker variable's cost: the count times what the port and levies charge.

    The price of a fuel from producers is not part of it: the market sets it, through
    the fuel's balance (fuel_balance).
    """
    v = vessel.name
    count = alg.counts[v]
    is_existing = alg.scope == BunkerScopeID.EXISTING

    for p, port in enumerate(vessel.route.ports):
        for f, fuel in vessel.usable_fuels.items():
            key = (v, p, f)
            if key not in alg.bunker:
                continue

            charge = calculate_port_charge(port, fuel, alg.idx)
            cost = charge + calculate_levy_cost(port, v, f, alg.idx)

            alg.model.set_cost(alg.bunker[key], count * cost)

            # a zero or negative price on a liquid-market fuel the port can supply is
            # typically unintended
            limit = port.expectation.bunkering_limit[f][alg.idx]

            if is_existing and fuel.liquid_market and cost <= 0.0 and limit > 0.0:
                logger.warning(
                    "The bunker price of %s for %s in %s is negative or zero (%s).",
                    fuel,
                    vessel,
                    port,
                    round(cost, 1),
                )


def _update_shore_power_costs(alg: BunkerAlgorithm, vessel: Vessel) -> None:
    """Set each shore-power variable's cost: the count times the cost per GJ."""
    v = vessel.name
    count = alg.counts[v]

    for p, port in enumerate(vessel.route.ports):
        if (v, p) not in alg.shore_power:
            continue

        costs = calculate_shore_power_costs(port, v, alg.idx)
        total_cost = sum(costs.values())

        alg.model.set_cost(alg.shore_power[v, p], count * total_cost)


def _update_moved_work_costs(alg: BunkerAlgorithm, vessel: Vessel) -> None:
    """
    Set each moved-work variable's cost: the count times the ship-years it adds.

    A day of work moved to bin k takes (t_k - 1) / D ship-years more than at the
    operating point (_moved_work), each at the vessel type's cost of a ship-year; a
    faster bin takes fewer and saves their cost.
    """
    moved = get_moved_work(alg, vessel)
    if moved is None:
        return

    count = alg.counts[vessel.name]
    cost = vessel.expectation.ship_year_cost[alg.idx]
    ship_years_added = subtract(moved.ship_years, 1.0) / DAYS_PER_YEAR

    for k, variable in moved.variables.items():
        alg.model.set_cost(variable, float(count * cost * ship_years_added[k]))
