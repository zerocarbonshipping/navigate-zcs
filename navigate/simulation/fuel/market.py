# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
The market of each fuel from producers: where it is sold, its supply and its orders.

A port sells such a fuel where it allows it and a producer exports it there. The
supply in place comes in tiers, one per producer, plant type and step its plants in
service and in the pipeline were decided at, at what a ton of it costs to run and
deliver then: the capital is spent, so only the operating cost counts. A producer
can still order plants at every step from the current one on, as many as its
development limit allows over the step; the plants of an order run and cost as the
tiers do once committed, and the expected bunkering decides the orders. A ton of
the fuel carries the same WTT at every port selling it, the average of its tiers,
unless the port sets its own.
"""

from __future__ import annotations

from itertools import chain
from typing import TYPE_CHECKING, NamedTuple

import numpy as np

from navigate.simulation.fuel._profiles import (
    build_order_increment,
    calculate_running_share,
    iterate_increments,
)
from navigate.simulation.fuel.logistics import (
    calculate_export_delivery_cost,
    calculate_export_delivery_wtt,
)
from navigate.util import divide_nonzero, step_lengths

if TYPE_CHECKING:
    from navigate.core.expectations import FuelExpectation
    from navigate.core.nodes.emission import Emission
    from navigate.core.nodes.fuel import Fuel
    from navigate.core.nodes.plant import Plant
    from navigate.core.nodes.port import Port
    from navigate.core.nodes.producer import Producer
    from navigate.util.types_ import FloatArray, FloatLike


class _Tier(NamedTuple):
    """The plants of one type a producer decided at one step, as a tier of supply."""

    plant: Plant
    origin: int

    # at each step from the current one on, in t/year, currency/t and, per emission,
    # t/t
    capacity: FloatArray
    cost: FloatArray
    wtt: dict[str, FloatLike]

    # at each step from the current one on, the capital its plants pay at their site
    # tiers beyond the capital of a plant, in currency/year
    site_premium: FloatArray


def calculate_fuels_on_sale(
    ports: dict[str, Port],
    producers: dict[str, Producer],
    fuels: dict[str, Fuel],
    idx: int,
) -> None:
    """
    Calculate which fuels each port sells, from the producers' export shares.

    A port sells a fuel where it allows bunkering of it; a fuel from producers only
    at the steps where a producer exports it there, as no other supply reaches it.

    Parameters
    ----------
    ports
        All ports in the simulation.
    producers
        All producers in the simulation.
    fuels
        All fuels in the simulation.
    idx
        Current time-step index.
    """
    forward = np.s_[idx:]

    for port_name, port in ports.items():
        on_sale = port.expectation.on_sale

        for fuel_name, fuel in fuels.items():
            is_sold = np.full_like(on_sale[fuel_name][forward], fuel.liquid_market)

            for producer in producers.values():
                share = producer.expectation.export_share[fuel_name][port_name]
                is_sold |= share[forward] > 0.0

            on_sale[fuel_name][forward] = is_sold & port.allow_bunkering[fuel_name]


def calculate_fuel_markets(
    fuels: dict[str, Fuel],
    producers: dict[str, Producer],
    ports: dict[str, Port],
    emissions: dict[str, Emission],
    timeline: FloatArray,
    idx: int,
    *,
    evolution_pending: bool,
) -> None:
    """
    Calculate each fuel's supply tiers and WTT at every step from the current one on.

    With the time-step's evolution pending, the markets are those the expected
    bunkering clears, and each producer can also order plants from the step on, whose
    profiles are written beside the tiers. Once the evolution has run, the markets
    are those the existing bunkering clears, and the tiers also give each plant type
    its `average_production_cost` and `average_production_wtt` at the step: those of
    its plants in service, weighted by their production.

    Parameters
    ----------
    fuels
        All fuels in the simulation not traded on a liquid market.
    producers
        All producers in the simulation.
    ports
        All ports in the simulation.
    emissions
        All emissions in the simulation.
    timeline
        Simulation timeline, in years.
    idx
        Current time-step index.
    evolution_pending
        Whether this time-step's decommissioning and commitment of orders are still
        to run. If not, they have run or, at the first time-step, do not run.
    """
    first_pending = 0 if evolution_pending else 1
    tiers: dict[str, list[_Tier]] = {name: [] for name in fuels}

    for producer in producers.values():
        producer_tiers = _calculate_tiers(producer, timeline, idx, first_pending)

        if evolution_pending:
            _write_ordering_slots(producer, timeline, idx)
            _write_order_profiles(producer, timeline, idx)
        else:
            _write_plant_averages(producer, producer_tiers, idx)

        for tier in producer_tiers:
            tiers[tier.plant.fuel.name].append(tier)

    for fuel_name, fuel in fuels.items():
        fuel_tiers = tiers[fuel_name]

        _write_supply_tiers(fuel.expectation, fuel_tiers, idx)
        _write_bunker_wtt(ports, fuel_name, fuel_tiers, emissions, idx)


def _calculate_tiers(
    producer: Producer, timeline: FloatArray, idx: int, first_pending: int
) -> list[_Tier]:
    """
    Calculate the producer's tiers of supply, one per plant type and origin.

    The plants of a type decided at one step produce and cost alike, so its
    increments in service and in the pipeline of that origin make one tier. A tier
    produces with the plants the producer's evolution keeps running at each step.
    Their site tiers raise only their capital, which the tier counts beside them.

    Parameters
    ----------
    producer
        The producer.
    timeline
        Simulation timeline, in years.
    idx
        Current time-step index.
    first_pending
        Step of the horizon from which the decommissioning is still to run.

    Returns
    -------
    list[_Tier]
        The tiers, their values at each step from the current one on.
    """
    times = timeline[idx:]
    plants = producer.plants
    running: dict[tuple[int, int], FloatArray] = {}
    premiums: dict[tuple[int, int], FloatArray] = {}

    cohorts = chain(
        iterate_increments(plants, producer.increments),
        iterate_increments(plants, producer.pipeline),
    )

    for p, plant, increment in cohorts:
        key = (p, increment.origin)
        share = calculate_running_share(plant, increment, times, first_pending)

        count = increment.count * share
        premium = (increment.capex_factor - 1.0) * count

        running[key] = running.get(key, 0.0) + count
        premiums[key] = premiums.get(key, 0.0) + premium

    tiers = []

    for (p, origin), count in running.items():
        premium_count = premiums[p, origin]
        tier = _build_tier(producer, plants[p], origin, count, premium_count, idx)
        tiers.append(tier)

    return tiers


def _build_tier(
    producer: Producer,
    plant: Plant,
    origin: int,
    count: FloatArray,
    premium_count: FloatArray,
    idx: int,
) -> _Tier:
    """
    Build the tier of the plants of a type decided at one step.

    A ton of it costs what the plants take to run that year and deliver, and carries
    the WTT of their production and of its delivery, both to the ports the producer
    exports the fuel to. Its plants pay the capital of a plant times the factor of
    their site tiers.

    Parameters
    ----------
    producer
        The producer.
    plant
        Plant type of the tier.
    origin
        Time-step index the plants were decided at.
    count
        Plants of the tier running at each step from the current one on.
    premium_count
        The same plants, each weighted by its factor on capital less 1.
    idx
        Current time-step index.

    Returns
    -------
    _Tier
        The tier.
    """
    expectation = plant.expectation
    shares = producer.expectation.export_share[plant.fuel.name].at[idx:]

    production = expectation.production[origin]
    capital_cost = expectation.levelized_capital_cost[origin]

    capacity = production * count
    operating_cost = expectation.operating_cost[origin][idx:]
    delivery_cost = calculate_export_delivery_cost(plant, shares, origin)
    site_premium = production * capital_cost * premium_count

    wtt = calculate_export_delivery_wtt(plant, shares, idx)
    for emission_name, production_wtt in expectation.production_wtt.items():
        wtt[emission_name] += production_wtt[origin]

    cost = operating_cost + delivery_cost

    return _Tier(plant, origin, capacity, cost, wtt, site_premium)


def _write_plant_averages(producer: Producer, tiers: list[_Tier], idx: int) -> None:
    """
    Set each plant type's production cost and WTT at the step, averaged over its tiers.

    The tiers weigh by their production, each at the levelized cost of a plant and
    the capital its plants pay beyond it at their site tiers. A plant type producing
    nothing has no average, which its results leave out.

    Parameters
    ----------
    producer
        The producer.
    tiers
        The producer's tiers.
    idx
        Current time-step index.
    """
    for plant in producer.plants:
        expectation = plant.expectation
        production: FloatLike = 0.0
        cost: FloatLike = 0.0
        wtts: dict[str, FloatLike] = dict.fromkeys(expectation.production_wtt, 0.0)

        for tier in tiers:
            if tier.plant is not plant:
                continue

            capacity = tier.capacity[0]
            production += capacity
            cost += capacity * expectation.levelized_production_cost[tier.origin]
            cost += tier.site_premium[0]

            for key, value in expectation.production_wtt.items():
                wtts[key] += capacity * value[tier.origin]

        average_cost = divide_nonzero(cost, production, default=np.nan)
        expectation.average_production_cost[idx] = average_cost

        for key, value in wtts.items():
            average_wtt = divide_nonzero(value, production, default=np.nan)
            expectation.average_production_wtt[key][idx] = average_wtt


def _write_supply_tiers(
    expectation: FuelExpectation, tiers: list[_Tier], idx: int
) -> None:
    """
    Write the tiers that produce at each step from the current one on.

    Parameters
    ----------
    expectation
        Expectation of the fuel.
    tiers
        The fuel's tiers from every producer.
    idx
        Current time-step index.
    """
    steps = expectation.length - idx
    capacities = np.reshape([tier.capacity for tier in tiers], (-1, steps))
    costs = np.reshape([tier.cost for tier in tiers], (-1, steps))

    for t in range(steps):
        is_running = capacities[:, t] > 0.0

        expectation.supply_capacity[idx + t] = capacities[is_running, t]
        expectation.supply_cost[idx + t] = costs[is_running, t]


def _write_bunker_wtt(
    ports: dict[str, Port],
    fuel_name: str,
    tiers: list[_Tier],
    emissions: dict[str, Emission],
    idx: int,
) -> None:
    """
    Set a fuel's WTT at the ports that set none: its tiers', weighted by capacity.

    Parameters
    ----------
    ports
        All ports in the simulation.
    fuel_name
        Name of the fuel.
    tiers
        The fuel's tiers from every producer.
    emissions
        All emissions in the simulation.
    idx
        Current time-step index.
    """
    capacity: FloatLike = 0.0
    totals: dict[str, FloatLike] = dict.fromkeys(emissions, 0.0)

    for tier in tiers:
        capacity += tier.capacity

        for emission_name, wtt in tier.wtt.items():
            totals[emission_name] += tier.capacity * wtt

    for emission_name, total in totals.items():
        key = (fuel_name, emission_name)
        wtt = divide_nonzero(total, capacity)

        # the WTT a port sets is the deck's, which its expectations write
        for port in ports.values():
            if port.fuel_wtt[key] is None:
                port.expectation.bunker_wtt[key][idx:] = wtt


def _write_ordering_slots(producer: Producer, timeline: FloatArray, idx: int) -> None:
    """
    Write the plants the producer can order at each step, for all its plant types.

    At each step from the current one on, the producer can order the plants its
    development limit allows over the step, shared by all its plant types.

    Parameters
    ----------
    producer
        The producer.
    timeline
        Simulation timeline, in years.
    idx
        Current time-step index.
    """
    forward = np.s_[idx:]
    lengths = step_lengths(timeline)[forward]

    rates = producer.maximum_development.get(timeline[forward])
    producer.expectation.ordering_slots[forward] = rates * lengths


def _write_order_profiles(producer: Producer, timeline: FloatArray, idx: int) -> None:
    """
    Write what the plants the producer can order at each step run and cost.

    A plant ordered at a step enters the pipeline as the step's commitment enters it
    (``build_order_increment``), runs until decommissioning retires it, and costs
    what the plants of its vintage take to run and deliver at each step.

    Parameters
    ----------
    producer
        The producer.
    timeline
        Simulation timeline, in years.
    idx
        Current time-step index.
    """
    forward = np.s_[idx:]
    times = timeline[forward]
    lengths = step_lengths(timeline)[forward]
    expectation = producer.expectation

    for plant in producer.plants:
        shares = expectation.export_share[plant.fuel.name].at[forward]
        running_shares = plant.expectation.order_running_share
        costs = expectation.order_cost[plant.name]

        for k, (time, length) in enumerate(zip(times, lengths, strict=True), idx):
            increment = build_order_increment(plant, 1.0, time, length, k)
            running = calculate_running_share(plant, increment, times, 0)

            operating_cost = plant.expectation.operating_cost[k][forward]
            delivery_cost = calculate_export_delivery_cost(plant, shares, k)

            running_shares[k][forward] = running
            costs[k][forward] = operating_cost + delivery_cost
