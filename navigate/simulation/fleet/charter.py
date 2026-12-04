# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Asset and cargo charter rates, NPVs and freight rate of each vessel."""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from navigate.simulation.economics import (
    Component,
    add_capex,
    add_fixed_opex,
    add_variable_opex,
    build_cargo_flow,
    calculate_net_present_value,
)
from navigate.simulation.fleet._speed_mix import calculate_speed_mix

if TYPE_CHECKING:
    from navigate.core.nodes.converter import Converter
    from navigate.core.nodes.tank import Tank
    from navigate.core.nodes.vessel import Vessel
    from navigate.util.types_ import FloatArray


def calculate_asset_charter(vessel: Vessel, timeline: FloatArray, idx: int) -> None:
    """
    Calculate the asset charter metrics of a vessel ordered at this time-step.

    The asset charter rate, in currency/year, is what a ship operator would pay a ship
    owner: the asset cost levelized over the vessel's operating years. Technology
    costs are left out: they enter the cargo charter metrics as the fleet-average
    carried technology charge, and the post-processed instantaneous freight rate
    reuses the asset charter NPV.

    Parameters
    ----------
    vessel
        Vessel whose asset charter metrics are calculated.
    timeline
        Simulation timeline, in years.
    idx
        Current time-step index.
    """
    component = _build_asset_component(vessel, timeline[idx])
    discount_rate = vessel.cost_of_capital.get(component.time_initial)

    capex_flow = component.capex_flow
    cost_flow = component.get_cost_flow()
    operating_flow = component.operating_flow

    # reference for non-dimensionalizing conversion investment NPVs
    capex_npv = calculate_net_present_value(capex_flow, discount_rate)

    # the asset cost levelized over the operating years, lead time excluded
    asset_charter_npv = calculate_net_present_value(cost_flow, discount_rate)
    annuity_factor = calculate_net_present_value(operating_flow, discount_rate)
    asset_charter_rate = asset_charter_npv / annuity_factor

    # the tied-up capital starts once the asset is in operation, as the lead time
    # is not modelled outside the financial calculations
    commence_idx = component.get_commence_index()
    tied_capital = component.tied_capital_flow[commence_idx:]

    expectation = vessel.expectation
    expectation.asset_charter_npv[idx] = asset_charter_npv
    expectation.capex_npv[idx] = capex_npv
    expectation.asset_charter_rate[idx] = asset_charter_rate
    expectation.tied_capital[idx] = tied_capital

    vessel.results.asset_charter_rate[idx] = asset_charter_rate


def calculate_cargo_charter(vessel: Vessel, timeline: FloatArray, idx: int) -> None:
    """
    Calculate the cargo charter rate and investment freight rate of a vessel.

    The total cost NPV adds the fuel cost NPV, which covers the bunker and policy
    expenses, and the carried technology charge to the asset charter NPV already
    calculated for this time-step. The cargo charter rate, in currency/year, is what a
    cargo owner would pay a ship operator: the total cost levelized over the
    operating years. The freight rate, in currency/cargo-mile, levelizes it over the
    cargo-miles delivered.

    The expected bunkering of a time-step may sail a ship's work at speeds that take
    more or fewer ship-years than one (``_calculate_expected_ship_years``). A ship then
    bears the expenses of one ship-year and carries the cargo-miles of one, so a
    time-step costs the charter of the ship-years the work took, plus its expenses,
    per cargo-mile of the work.

    Parameters
    ----------
    vessel
        Vessel whose cargo charter metrics are calculated.
    timeline
        Simulation timeline, in years.
    idx
        Current time-step index.
    """
    # the vessel is ordered at this time-step and enters service after its lead time
    lead_time = vessel.lead_time.get()
    component = build_fuel_component(vessel, lead_time, timeline, idx)
    discount_rate = vessel.cost_of_capital.get(component.time_initial)

    forward = np.s_[idx:]
    expectation = vessel.expectation
    asset_charter_npv = expectation.asset_charter_npv[idx]
    technology_rate = expectation.technology_charter_rate[idx]
    cargo_miles = _calculate_expected_cargo_miles(vessel, forward)

    fuel_cost_flow = component.get_cost_flow()
    operating_flow = component.operating_flow
    cargo_flow = build_cargo_flow(component, cargo_miles, timeline[forward])

    fuel_npv = calculate_net_present_value(fuel_cost_flow, discount_rate)
    cargo_npv = calculate_net_present_value(cargo_flow, discount_rate)

    # present value of 1 currency/year over the operating years, lead time excluded
    annuity_factor = calculate_net_present_value(operating_flow, discount_rate)

    # the fleet-average carried technology charge is locked at this step like fixed
    # OPEX; the fleet average matches the fuel expenses, which reflect fleet-average
    # technology uptake
    cost_npv = asset_charter_npv + fuel_npv + technology_rate * annuity_factor
    cargo_charter_rate = cost_npv / annuity_factor
    freight_rate = cost_npv / cargo_npv

    expectation.freight_rate[idx] = freight_rate

    vessel.results.cargo_charter_rate[idx] = cargo_charter_rate
    vessel.results.investment_freight_rate[idx] = freight_rate


def calculate_fuel_and_policy_expenses(vessel: Vessel, idx: slice) -> FloatArray:
    """
    Calculate a vessel's expected fuel and policy expenses, the sum of their terms.

    The expected bunkering of a time-step settles the expenses of a ship's work over
    the ship-years it took for it (``_calculate_expected_ship_years``), of which a
    ship bears one.

    Parameters
    ----------
    vessel
        Vessel whose expected expenses are summed.
    idx
        Time-steps of the expenses.

    Returns
    -------
    FloatArray
        Fuel and policy expenses of one ship at each of the time-steps, in
        currency/year.
    """
    expenses = np.asarray(sum(vessel.expectation.expenses.at[idx].values()))
    return expenses / _calculate_expected_ship_years(vessel, idx)


def calculate_ship_charter(vessel: Vessel, idx: int) -> float:
    """
    Calculate what one more vessel of a type costs a year to charter.

    A vessel chartered in to carry the work a lower speed leaves undone costs its
    asset charter and the fleet-average carried technology charge, as in the cargo
    charter. Before the time-step's technology installation, the charge is the one
    the previous time-step left (``transfer_technology_charter_rate``).

    Parameters
    ----------
    vessel
        Vessel type chartered in.
    idx
        Current time-step index.

    Returns
    -------
    float
        Charter of a ship-year, in currency/year.
    """
    expectation = vessel.expectation
    asset_rate = expectation.asset_charter_rate[idx]
    technology_rate = expectation.technology_charter_rate[idx]

    charter: float = asset_rate + technology_rate
    return charter


def build_fuel_component(
    vessel: Vessel, lead_time: float, timeline: FloatArray, idx: int
) -> Component:
    """
    Build the component holding the expected fuel cost flow of one vessel.

    The flow starts at this time-step and spans the lead time and the vessel type's
    lifetime: a newbuild ordered now enters service after the vessel type's lead time,
    a vessel already in service has none. The fuel and policy expenses over the
    remaining timeline are interpolated onto the component's year grid; the unit
    metric makes the variable OPEX equal that series.

    Parameters
    ----------
    vessel
        Vessel type providing the lifetime and the expected fuel and policy expenses.
    lead_time
        Years from this time-step until the vessel enters service.
    timeline
        Simulation timeline, in years.
    idx
        Current time-step index.

    Returns
    -------
    Component
        Component holding the fuel cost flow.
    """
    lifetime = vessel.lifetime.get()
    component = Component(lead_time, lifetime, timeline[idx])

    forward = np.s_[idx:]
    expenses = calculate_fuel_and_policy_expenses(vessel, forward)
    times = timeline[forward]

    def metric(time: float) -> float:
        return 1.0

    def price(time: FloatArray) -> FloatArray:
        return np.interp(time, times, expenses)

    add_variable_opex(component, metric, price)

    return component


def _build_asset_component(vessel: Vessel, time_initial: float) -> Component:
    """
    Build the component holding a vessel's asset cost flow.

    The cost flow holds the CAPEX and fixed OPEX of the vessel, its converters and
    its tanks.

    Parameters
    ----------
    vessel
        Vessel whose asset cost flow is built.
    time_initial
        Time at which the vessel is ordered, in years.

    Returns
    -------
    Component
        Component holding the asset cost flow.
    """
    component = _initialize_vessel_component(vessel, time_initial)

    add_capex(component, vessel.capex.get)
    add_fixed_opex(component, vessel.opex.get)

    for converter in vessel.get_converters():
        capacity = converter.power_capacity.get()
        _add_machinery_cost(vessel, component, converter, capacity)

    for tank in vessel.tanks:
        volume = tank.volume.get()
        _add_machinery_cost(vessel, component, tank, volume)

    return component


def _initialize_vessel_component(vessel: Vessel, time_initial: float) -> Component:
    """
    Create the cost-flow component spanning a vessel's lead time and lifetime.

    Parameters
    ----------
    vessel
        Vessel whose lead time and lifetime set the flow horizon.
    time_initial
        Time at which the vessel is ordered, in years.

    Returns
    -------
    Component
        Component ready to receive cost flows.
    """
    lead_time = vessel.lead_time.get()
    lifetime = vessel.lifetime.get()

    return Component(lead_time, lifetime, time_initial)


def _add_machinery_cost(
    vessel: Vessel,
    component: Component,
    machinery: Converter | Tank,
    scale: float,
) -> None:
    """
    Add a machinery item's CAPEX and fixed OPEX, scaled by its capacity.

    A subcomponent carries the machinery's own lifetime and replacements.

    Parameters
    ----------
    vessel
        Vessel owning the machinery.
    component
        Root component accumulating the vessel's cost flows.
    machinery
        Converter or tank whose costs are added.
    scale
        Capacity the costs are scaled by: the power capacity of a converter, the
        size of a tank.
    """
    subcomponent = _initialize_vessel_component(vessel, component.time_initial)
    subcomponent.attach_machinery_cycle(machinery)

    def capex(time: float) -> float:
        return machinery.capex.get(time) * scale

    def opex(time: float) -> float:
        return machinery.opex.get(time) * scale

    add_capex(subcomponent, capex)
    add_fixed_opex(subcomponent, opex)
    component.add_component(subcomponent)


def _calculate_expected_cargo_miles(vessel: Vessel, idx: slice) -> FloatArray:
    """
    Calculate the cargo-miles a ship carries in the expected bunkering.

    A ship carries its share of the work: the cargo-miles of the speed bins it sails,
    where the vessel type has speed bins, and the operating point's elsewhere.

    Parameters
    ----------
    vessel
        Vessel type of the ship.
    idx
        Time-steps of the expected bunkering.

    Returns
    -------
    FloatArray
        Cargo-miles at each of the time-steps, in cargo-miles/year.
    """
    expectation = vessel.expectation
    bins = expectation.speed_bins

    if bins is None:
        return expectation.cargo_miles[idx]

    shares = expectation.speed_bin_shares[idx]
    mixes = [calculate_speed_mix(bins, a) for a in shares]

    return np.array([bins.cargo_miles @ mix.time_shares for mix in mixes])


def _calculate_expected_ship_years(vessel: Vessel, idx: slice) -> FloatArray:
    """
    Calculate the ship-years the expected bunkering takes for a ship's work.

    The work is that of a ship-year at the operating point the expected bunkering
    ran with. Where the vessel type has speed bins, the bunkering may sail part of it
    at other speeds, which take more or fewer ship-years for it
    (``calculate_speed_mix``); elsewhere it takes one.

    Parameters
    ----------
    vessel
        Vessel type of the work.
    idx
        Time-steps of the expected bunkering.

    Returns
    -------
    FloatArray
        Ship-years at each of the time-steps, in ship-years per ship-year.
    """
    expectation = vessel.expectation
    bins = expectation.speed_bins

    if bins is None:
        return np.ones_like(expectation.cargo_miles[idx])

    shares = expectation.speed_bin_shares[idx]
    return np.array([calculate_speed_mix(bins, a).ship_years for a in shares])
