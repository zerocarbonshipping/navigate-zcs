# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
Set the objective coefficients of the vessel, market, EPC and regulation variables.

Each is a variable's cost in its year, weighted by the year's discount
(``set_annual_cost``), but an order's and its site orders', which are charged over
the years its plants run (``_orders``), and the EPC columns', which are charged over
the step ending at their date (``set_step_cost``).
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from navigate.core.enum_ import BunkerScopeID
from navigate.simulation.bunker._costs import (
    calculate_levy_cost,
    calculate_port_charge,
    calculate_shore_power_costs,
)
from navigate.simulation.bunker._epc import iterate_epc_sectors
from navigate.simulation.bunker._moved_work import get_moved_work
from navigate.simulation.bunker._year_weights import set_annual_cost, set_step_cost
from navigate.util import DAYS_PER_YEAR, subtract

if TYPE_CHECKING:
    from navigate.core.nodes.plant import Plant
    from navigate.core.nodes.vessel import Vessel
    from navigate.simulation.bunker._year_block import YearBlock
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm

logger = logging.getLogger(__name__)


def set_vessel_objectives(
    alg: BunkerAlgorithm, block: YearBlock, vessel: Vessel
) -> None:
    """
    Set the objective coefficients of a vessel's variables.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The year block.
    vessel
        Vessel whose objective coefficients are set.
    """
    _set_bunker_costs(alg, block, vessel)
    _set_shore_power_costs(alg, block, vessel)
    _set_moved_work_costs(alg, block, vessel)


def set_market_objectives(alg: BunkerAlgorithm, block: YearBlock) -> None:
    """
    Set the objective coefficients of the fuel markets' supply and output variables.

    A supply or output variable is a total of the market, in t/year, at what a ton
    of its tier, or of the plants of its order, costs to run and deliver in the year.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The year block.
    """
    for (f, k), supply in block.supply.items():
        costs = alg.produced_fuels[f].expectation.supply_cost[block.idx]
        set_annual_cost(alg, block, supply, costs[k])

    for running in block.running_orders:
        costs = running.producer.expectation.order_cost[running.plant.name]
        cost = costs[running.ordered_at.idx][block.idx]
        set_annual_cost(alg, block, block.output[running.output_key], cost)


def set_epc_objectives(alg: BunkerAlgorithm, block: YearBlock) -> None:
    r"""
    Set the cost of a year's EPC investment and slots, at the step's weight.

    A unit of capacity added costs Z, and a slot of tier q of J the adder Y q / J, of
    the tier slope Y, both shares of capital a year over the step ending at the
    block's date, here in the sector's unit F_g (``_epc``).

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The year block.
    """
    for producer, layout in iterate_epc_sectors(alg, block):
        name = producer.name
        expectation = producer.expectation
        tiers = layout.sector.tiers
        tier_slope = expectation.epc_tier_slope[block.idx]

        for tier in range(tiers):
            adder = tier_slope * tier / tiers
            set_step_cost(alg, block, block.epc_slots[name, tier], adder * layout.unit)

        investment = block.epc_investment.get(name)
        if investment is None:
            continue

        cost = expectation.epc_investment_cost[block.idx]
        set_step_cost(alg, block, investment, cost * layout.unit)


def set_order_objectives(alg: BunkerAlgorithm) -> None:
    r"""
    Set the objective coefficient of each order and site order: its capital charge.

    An order of plant type u at step h is charged the levelized capital cost of a
    plant decided then on the capacity of each year j it runs in the LP, weighted by
    the year, C_{u,h} = \kappa_{u,h} \sum_j \omega_j \theta_{u,h}(j), per t/year
    ordered, and its site order in tier \ell the capital beyond it,
    (m_{u,\ell} - 1) C_{u,h} (``_orders``).

    Parameters
    ----------
    alg
        The algorithm instance, every year block built.
    """
    for ordered_at in alg.blocks:
        for producer in alg.producers.values():
            for plant in producer.plants:
                key = (producer.name, plant.name)
                order = ordered_at.order.get(key)
                if order is None:
                    continue

                expectation = plant.expectation
                capital_cost = expectation.levelized_capital_cost[ordered_at.idx]
                shares = expectation.order_running_share[ordered_at.idx]

                charge = sum(
                    year.weight * shares[year.idx] * capital_cost for year in alg.blocks
                )
                alg.model.set_cost(order, charge)

                if plant.has_site_tiers:
                    _set_site_order_costs(alg, ordered_at, key, plant, charge)


def set_regulation_objectives(alg: BunkerAlgorithm, block: YearBlock) -> None:
    """
    Set the objective coefficients of the regulations' remedial factors.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The year block.
    """
    for r, v in block.regulation_rhs_individual:
        cost = alg.regulations[r].expectation.remedial_cost[block.idx]
        remedial_factor = block.remedial_factor_individual[r, v]
        set_annual_cost(alg, block, remedial_factor, block.counts[v] * cost)

    for r in block.regulation_rhs_flexibility:
        cost = alg.regulations[r].expectation.remedial_cost[block.idx]
        remedial_factor = block.remedial_factor_flexibility[r]
        set_annual_cost(alg, block, remedial_factor, cost)


def _set_bunker_costs(alg: BunkerAlgorithm, block: YearBlock, vessel: Vessel) -> None:
    """
    Set each bunker variable's cost: the count times what the port and levies charge.

    The price of a fuel from producers is not part of it: the market sets it, through
    the fuel's balance (fuel_balance).
    """
    v = vessel.name
    count = block.counts[v]
    is_existing = alg.scope == BunkerScopeID.EXISTING

    for p, port in enumerate(vessel.route.ports):
        for f, fuel in vessel.usable_fuels.items():
            key = (v, p, f)
            if key not in block.bunker:
                continue

            charge = calculate_port_charge(port, fuel, block.idx)
            cost = charge + calculate_levy_cost(port, v, f, block.idx)

            set_annual_cost(alg, block, block.bunker[key], count * cost)

            # a zero or negative price on a liquid-market fuel the port can supply is
            # typically unintended
            limit = port.expectation.bunkering_limit[f][block.idx]

            if is_existing and fuel.liquid_market and cost <= 0.0 and limit > 0.0:
                logger.warning(
                    "The bunker price of %s for %s in %s is negative or zero (%s).",
                    fuel,
                    vessel,
                    port,
                    round(cost, 1),
                )


def _set_shore_power_costs(
    alg: BunkerAlgorithm, block: YearBlock, vessel: Vessel
) -> None:
    """Set each shore-power variable's cost: the count times the cost per GJ."""
    v = vessel.name
    count = block.counts[v]

    for p, port in enumerate(vessel.route.ports):
        if (v, p) not in block.shore_power:
            continue

        costs = calculate_shore_power_costs(port, v, block.idx)
        total_cost = sum(costs.values())

        set_annual_cost(alg, block, block.shore_power[v, p], count * total_cost)


def _set_moved_work_costs(
    alg: BunkerAlgorithm, block: YearBlock, vessel: Vessel
) -> None:
    """
    Set each moved-work variable's cost: the count times the ship-years it adds.

    A day of work moved to bin k takes (t_k - 1) / D ship-years more than at the
    operating point (_moved_work), each at the vessel type's cost of a ship-year; a
    faster bin takes fewer and saves their cost.
    """
    moved = get_moved_work(block, vessel)
    if moved is None:
        return

    count = block.counts[vessel.name]
    cost = vessel.expectation.ship_year_cost[block.idx]
    ship_years_added = subtract(moved.ship_years, 1.0) / DAYS_PER_YEAR

    for k, variable in moved.variables.items():
        set_annual_cost(alg, block, variable, float(count * cost * ship_years_added[k]))


def _set_site_order_costs(
    alg: BunkerAlgorithm,
    block: YearBlock,
    key: tuple[str, str],
    plant: Plant,
    charge: float,
) -> None:
    """
    Set each site order's cost: the capital its tier's factor adds to the order's.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        Year block of the step ordered at.
    key
        Producer and plant type of the order.
    plant
        Plant type of the order.
    charge
        Capital charge of the order, per t/year ordered.
    """
    for tier, factor in enumerate(plant.site_capex_factor):
        site_order = block.site_order[*key, tier]
        alg.model.set_cost(site_order, (factor - 1.0) * charge)
