# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
The market of each fuel from producers: where it is sold, its supply and its entrants.

A port sells such a fuel where it allows it and a producer exports it there. The
supply in place comes in tiers, one per producer, plant type and step its plants in
service and in the pipeline were decided at, at what a ton of it costs to run and
deliver then: the capital is spent, so only the operating cost counts. A plant that
could still be ordered and delivered by a step enters at the full levelized cost of the
vintage delivered then, up to the plants the producer's development limit and feed gaps
let it order by then. A ton of the fuel carries the same WTT at every port selling it,
the average of its tiers, unless the port sets its own.
"""

from __future__ import annotations

from itertools import chain
from typing import TYPE_CHECKING, NamedTuple

import numpy as np

from navigate.simulation.fuel._profiles import (
    calculate_running_share,
    iterate_increments,
)
from navigate.simulation.fuel.feed import calculate_feed_delivery
from navigate.simulation.fuel.logistics import (
    calculate_export_delivery_cost,
    calculate_export_delivery_wtt,
)
from navigate.util import DAYS_PER_YEAR, divide_nonzero, step_lengths, subtract

if TYPE_CHECKING:
    from navigate.core.expectations import FuelExpectation
    from navigate.core.nodes.emission import Emission
    from navigate.core.nodes.fuel import Fuel
    from navigate.core.nodes.plant import Plant
    from navigate.core.nodes.port import Port
    from navigate.core.nodes.producer import Producer
    from navigate.util.types_ import FloatArray, FloatLike, IntArray


class _Tier(NamedTuple):
    """The plants of one type a producer decided at one step, as a tier of supply."""

    plant: Plant
    origin: int

    # at each step from the current one on, in t/year, currency/t and, per emission,
    # t/t
    capacity: FloatArray
    cost: FloatArray
    wtt: dict[str, FloatLike]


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


def calculate_fuel_market(
    fuels: dict[str, Fuel],
    producers: dict[str, Producer],
    ports: dict[str, Port],
    emissions: dict[str, Emission],
    timeline: FloatArray,
    idx: int,
    *,
    planning_pending: bool,
) -> None:
    """
    Calculate each fuel's supply tiers and WTT, and each producer's entry offers.

    All cover every step from the current one on. The entry offers read the producers'
    feed gaps, so these are calculated in the same planning state first. The tiers
    also give each plant type the cost and WTT its plants in service and in the
    pipeline average, weighted by their production.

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
    planning_pending
        Whether this time-step's pipeline planning and decommissioning are still to
        run. If not, the plants it planned are in the pipeline, and plants can still be
        ordered from the next time step on.
    """
    first_pending = 0 if planning_pending else 1
    tiers: dict[str, list[_Tier]] = {name: [] for name in fuels}

    for producer in producers.values():
        producer_tiers = _calculate_tiers(producer, timeline, idx, first_pending)
        _write_plant_averages(producer, producer_tiers, idx)
        _calculate_entry_offers(producer, timeline, idx, first_pending)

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

    cohorts = chain(
        iterate_increments(plants, producer.increments),
        iterate_increments(plants, producer.pipeline),
    )

    for p, plant, increment in cohorts:
        key = (p, increment.origin)
        share = calculate_running_share(plant, increment, times, first_pending)
        running[key] = running.get(key, 0.0) + increment.count * share

    tiers = []

    for (p, origin), count in running.items():
        tier = _build_tier(producer, plants[p], origin, count, timeline, idx)
        tiers.append(tier)

    return tiers


def _build_tier(
    producer: Producer,
    plant: Plant,
    origin: int,
    count: FloatArray,
    timeline: FloatArray,
    idx: int,
) -> _Tier:
    """
    Build the tier of the plants of a type decided at one step.

    A ton of it costs what the plants take to run that year and deliver, and carries
    the WTT of their production and of its delivery, both to the ports the producer
    exports the fuel to.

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
    timeline
        Simulation timeline, in years.
    idx
        Current time-step index.

    Returns
    -------
    _Tier
        The tier.
    """
    expectation = plant.expectation
    shares = producer.expectation.export_share[plant.fuel.name].at[idx:]

    capacity = expectation.production[origin] * count
    operating_cost = _calculate_operating_cost(plant, origin, timeline, idx)
    delivery_cost = calculate_export_delivery_cost(plant, shares, origin)

    wtt = calculate_export_delivery_wtt(plant, shares, idx)
    for emission_name, production_wtt in expectation.production_wtt.items():
        wtt[emission_name] += production_wtt[origin]

    return _Tier(plant, origin, capacity, operating_cost + delivery_cost, wtt)


def _calculate_operating_cost(
    plant: Plant, origin: int, timeline: FloatArray, idx: int
) -> FloatArray:
    """
    Calculate the operating cost of a plant decided at a step, at each step from now on.

    The plant's operating cost runs by its years since commissioning, so a step reads
    it at its time less the plant's commissioning; a step before the commissioning
    reads the first year's.

    Parameters
    ----------
    plant
        Plant type.
    origin
        Time-step index the plant was decided at.
    timeline
        Simulation timeline, in years.
    idx
        Current time-step index.

    Returns
    -------
    FloatArray
        Operating cost at each step from the current one on, in currency/t.
    """
    expectation = plant.expectation
    flow = expectation.operating_cost[origin]
    commissioning = timeline[origin] + expectation.lead_time[origin]

    years = np.arange(flow.size)
    cost: FloatArray = np.interp(timeline[idx:] - commissioning, years, flow)
    return cost


def _write_plant_averages(producer: Producer, tiers: list[_Tier], idx: int) -> None:
    """
    Set each plant type's production cost and WTT, averaged over its tiers.

    The tiers weigh by their production. A plant type producing nothing has no
    average, which its results leave out.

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

            production += tier.capacity
            cost += tier.capacity * expectation.levelized_production_cost[tier.origin]

            for key, value in expectation.production_wtt.items():
                wtts[key] += tier.capacity * value[tier.origin]

        average_cost = divide_nonzero(cost, production, default=np.nan)
        expectation.guaranteed_production_cost[idx:] = average_cost

        for key, value in wtts.items():
            average_wtt = divide_nonzero(value, production, default=np.nan)
            expectation.guaranteed_production_wtt[key][idx:] = average_wtt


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


def _calculate_entry_offers(
    producer: Producer, timeline: FloatArray, idx: int, first_pending: int
) -> None:
    """
    Set the producer's entry offers from the plants it can still order.

    At each step from the first whose planning is pending, the producer can order the
    plants its development limit allows over that step, shared by all its plant types.
    A plant type offers at a step the plants ordered from now on that are delivered by
    then, at the levelized production and delivery cost of the last of them to be
    ordered, as the latest vintage delivered; it offers nothing at a step no order
    reaches, and nothing at all where the producer may not build it.

    Parameters
    ----------
    producer
        The producer.
    timeline
        Simulation timeline, in years.
    idx
        Current time-step index.
    first_pending
        Step of the horizon from which the pipeline planning is still to run.
    """
    forward = np.s_[idx:]
    times = timeline[forward]
    expectation = producer.expectation

    rates = producer.maximum_development.get(times)
    development = rates * step_lengths(timeline)[forward]
    development[:first_pending] = 0.0

    shared_orders = np.zeros((times.size, times.size))

    for plant in producer.plants:
        delivery = times + plant.expectation.lead_time[forward]
        orders = _calculate_orders(development, delivery, times)

        # a plant type the producer may not build is ordered at no step
        if not producer.allow_plants[plant.name]:
            orders[:] = 0.0

        _write_entry_offer(producer, plant, orders, idx)

        # every plant type orders from the same development, so a step counts once
        # toward the shared count where any of them is delivered by the step
        shared_orders = np.maximum(shared_orders, orders)

    expectation.entry_development[forward] = np.sum(shared_orders, axis=0)

    for feed_name in expectation.entry_feed_gap:
        gap = _calculate_entry_feed_gap(producer, feed_name, development, times, idx)
        expectation.entry_feed_gap[feed_name][forward] = gap


def _calculate_orders(
    development: FloatArray, delivery: FloatArray, times: FloatArray
) -> FloatArray:
    """
    Calculate the plants orderable at each step that are delivered by each step.

    Parameters
    ----------
    development
        Plants the producer can order at each of the steps.
    delivery
        Delivery of a plant ordered at each of the steps, in years.
    times
        Times of the steps, from the current one on, in years.

    Returns
    -------
    FloatArray
        Plants orderable at each step (rows) and delivered by each step (columns).
    """
    # a delivery less than a day past a step is on time for it, as whole years from a
    # date can end most of a day off its anniversary
    lateness = subtract(delivery[:, None], times, tolerance=1.0 / DAYS_PER_YEAR)
    return np.where(lateness <= 0.0, development[:, None], 0.0)


def _find_vintages(orders: FloatArray) -> IntArray:
    """
    Find the last step ordering plants that are delivered by each step.

    Parameters
    ----------
    orders
        Plants orderable at each step (rows) that are delivered by each step (columns).

    Returns
    -------
    IntArray
        Index of the last ordering step among the rows, per column; -1 where no step
        orders a plant delivered by it.
    """
    is_ordered = orders > 0.0
    last = is_ordered.shape[0] - 1 - np.argmax(is_ordered[::-1], axis=0)

    return np.where(np.any(is_ordered, axis=0), last, -1)


def _write_entry_offer(
    producer: Producer, plant: Plant, orders: FloatArray, idx: int
) -> None:
    """
    Write a plant type's entry offer at each step from the current one on.

    Parameters
    ----------
    producer
        The producer.
    plant
        Plant type offered.
    orders
        Plants of the type orderable at each step (rows) that are delivered by each
        step (columns).
    idx
        Current time-step index.
    """
    forward = np.s_[idx:]
    expectation = producer.expectation
    plant_expectation = plant.expectation
    name = plant.name

    vintages = _find_vintages(orders)
    is_offered = vintages >= 0
    origins = idx + np.maximum(vintages, 0)

    shares = expectation.export_share[plant.fuel.name].at[forward]
    production_cost = plant_expectation.levelized_production_cost[origins]
    delivery_cost = calculate_export_delivery_cost(plant, shares, origins)

    count = np.sum(orders, axis=0)
    production = plant_expectation.production[origins]
    cost = production_cost + delivery_cost

    expectation.entry_count[name][forward] = np.where(is_offered, count, 0.0)
    expectation.entry_production[name][forward] = np.where(is_offered, production, 0.0)
    expectation.entry_cost[name][forward] = np.where(is_offered, cost, np.inf)

    for feed_name, conversion in plant_expectation.feed_conversion.items():
        feed_conversion = np.where(is_offered, conversion[origins], 0.0)
        expectation.entry_feed_conversion[name, feed_name][forward] = feed_conversion


def _calculate_entry_feed_gap(
    producer: Producer,
    feed_name: str,
    development: FloatArray,
    times: FloatArray,
    idx: int,
) -> FloatArray:
    """
    Calculate the gap of a feed the plants entering by each step share.

    It is the feed gap of the last plant using the feed that can be ordered and
    delivered by the step: the supply at its delivery after the feed the plants in
    service and in the pipeline reserve then.

    Parameters
    ----------
    producer
        The producer.
    feed_name
        Name of the feed.
    development
        Plants the producer can order at each of the steps.
    times
        Times of the steps, from the current one on, in years.
    idx
        Current time-step index.

    Returns
    -------
    FloatArray
        Gap of the feed at each step, in tons/year: unbounded where the feed has no
        limit or no plant uses it, and zero where no plant using it is delivered.
    """
    unbounded = np.full(times.size, np.inf)

    if producer.feed_limits[feed_name] is None:
        return unbounded

    delivery = calculate_feed_delivery(producer, feed_name, times)
    if delivery is None:
        return unbounded

    orders = _calculate_orders(development, delivery, times)
    vintages = _find_vintages(orders)
    gaps = producer.expectation.feed_gap[feed_name][idx + np.maximum(vintages, 0)]

    return np.where(vintages >= 0, gaps, 0.0)
