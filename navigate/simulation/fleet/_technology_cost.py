# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""The cost of a fleet's technologies: cost flows, present values and yearly charges."""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from navigate.simulation.economics import (
    Component,
    add_capex,
    add_fixed_opex,
    calculate_levelized_cost,
    calculate_net_present_value,
    expand_to_flow,
)

if TYPE_CHECKING:
    from navigate.core.nodes.fleet import Fleet
    from navigate.core.nodes.technology import Technology
    from navigate.core.nodes.vessel import Vessel
    from navigate.util.types_ import FloatArray


def build_technology_cost_flows(
    fleet: Fleet, horizon: float, time: float
) -> list[FloatArray]:
    """
    Build each technology's CAPEX and OPEX cost flow over a horizon.

    The flows start at the decision time and span the ``horizon`` years the
    installation serves, the last partial year prorated. A replacement whose lifetime
    outlasts the horizon is charged for the share of it the horizon holds.

    Parameters
    ----------
    fleet
        Fleet holding the technologies.
    horizon
        Time the installation serves, in years.
    time
        Decision time, in years.

    Returns
    -------
    list[FloatArray]
        Cost flow of each technology, in the fleet's technology order, in
        currency/year.
    """
    flows = []

    for technology in fleet.technologies:
        flows.append(_build_cost_flow(technology, horizon, time))

    return flows


def _build_cost_flow(technology: Technology, horizon: float, time: float) -> FloatArray:
    """Build a technology's CAPEX, OPEX and replacement cost flow over a horizon."""
    component = Component(0.0, horizon, time)
    component.attach_machinery_cycle(technology)

    add_capex(component, technology.capex.get)
    add_fixed_opex(component, technology.opex.get)

    return component.get_cost_flow()


def calculate_technology_costs(
    cost_flows: list[FloatArray], discount_rate: float
) -> FloatArray:
    """
    Calculate the present value of each technology's cost flow.

    Parameters
    ----------
    cost_flows
        Cost flow of each technology, in currency/year.
    discount_rate
        Discount rate of the investment, fraction.

    Returns
    -------
    FloatArray
        Present value of the CAPEX, OPEX and replacements of each technology, in the
        fleet's technology order, in currency.
    """
    costs = [calculate_net_present_value(flow, discount_rate) for flow in cost_flows]

    return np.array(costs)


def calculate_technology_charter_rates(
    cost_flows: list[FloatArray], vessel: Vessel, horizon: float
) -> FloatArray:
    """
    Levelize each technology's cost into a yearly charge over the horizon it serves.

    The horizon is the vessel lifetime for a technology installed at build and the
    remaining lifetime for a retrofit. The vessel cost of capital levelizes the cost,
    so the charge is consistent with the freight-rate NPVs it feeds; the adoption
    decision keeps its own discount rate. Discounting the constant charge over the
    horizon at that rate reproduces the present value of the cost flow exactly.

    Parameters
    ----------
    cost_flows
        Cost flow of each technology over the horizon, in currency/year.
    vessel
        Vessel type carrying the technologies, whose cost of capital governs the
        levelization.
    horizon
        Time the installation serves, in years.

    Returns
    -------
    FloatArray
        Constant yearly charge of each technology, in the fleet's technology order,
        in currency/year per vessel carrying it.
    """
    discount_rate = vessel.cost_of_capital.get()

    # the leveling flow prorates the final partial year as the cost flows do, so a
    # charge is recovered over exactly the horizon
    level_flow = expand_to_flow(horizon, 1.0)
    rates = []

    for cost_flow in cost_flows:
        rate = calculate_levelized_cost(cost_flow, level_flow, discount_rate)
        rates.append(rate)

    return np.array(rates)
