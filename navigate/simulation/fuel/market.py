# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
The market of each produced fuel: the supply in place and the plants that could enter.

The supply in place comes in tiers, one per cohort of plants guaranteed to produce at
a step, at what a ton of it costs to run and deliver then: the capital is spent, so
only the operating cost counts. A plant that could still be ordered and delivered by a
step enters at the full levelized cost of the vintage delivered then, up to the plants
the producer's development limit and feed gaps let it order by then.
"""

from __future__ import annotations

from itertools import chain
from typing import TYPE_CHECKING

import numpy as np

from navigate.simulation.fuel._profiles import (
    calculate_running_share,
    iterate_increments,
)
from navigate.simulation.fuel.feed import calculate_feed_delivery
from navigate.simulation.fuel.logistics import calculate_export_delivery_cost
from navigate.util import DAYS_PER_YEAR, average_yearly_flow, step_lengths, subtract

if TYPE_CHECKING:
    from navigate.core.expectations import FuelExpectation
    from navigate.core.increment import PlantIncrement
    from navigate.core.nodes.fuel import Fuel
    from navigate.core.nodes.plant import Plant
    from navigate.core.nodes.producer import Producer
    from navigate.util.types_ import FloatArray, IntArray


def calculate_fuel_market(
    fuels: dict[str, Fuel],
    producers: dict[str, Producer],
    timeline: FloatArray,
    idx: int,
    *,
    planning_pending: bool,
) -> None:
    """
    Calculate the supply tiers of each fuel and the entry offers of each producer.

    Both cover every step from the current one on and follow the producers' evolution
    expectations and feed gaps, which are calculated in the same planning state first.

    Parameters
    ----------
    fuels
        All fuels in the simulation not traded on a liquid market.
    producers
        All producers in the simulation.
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

    _calculate_supply_tiers(fuels, producers, timeline, idx, first_pending)

    for producer in producers.values():
        _calculate_entry_offers(producer, timeline, idx, first_pending)


def _calculate_supply_tiers(
    fuels: dict[str, Fuel],
    producers: dict[str, Producer],
    timeline: FloatArray,
    idx: int,
    first_pending: int,
) -> None:
    """
    Set the tiers of each fuel's supply from its plants guaranteed to produce.

    A tier is an increment in service or in the pipeline, at the production it runs
    at, as the producers' guaranteed production counts it, and at its operating cost
    plus its delivery cost to the ports it is exported to.

    Parameters
    ----------
    fuels
        All fuels in the simulation not traded on a liquid market.
    producers
        All producers in the simulation.
    timeline
        Simulation timeline, in years.
    idx
        Current time-step index.
    first_pending
        Step of the horizon from which the decommissioning is still to run.
    """
    forward = np.s_[idx:]
    times = timeline[forward]

    capacities: dict[str, list[FloatArray]] = {name: [] for name in fuels}
    costs: dict[str, list[FloatArray]] = {name: [] for name in fuels}

    for producer in producers.values():
        export_shares = producer.expectation.export_share
        plants = producer.plants
        cohorts = chain(
            iterate_increments(plants, producer.increments),
            iterate_increments(plants, producer.pipeline),
        )

        for _, plant, increment in cohorts:
            fuel_name = plant.fuel.name
            origin = increment.origin
            production = plant.expectation.production[origin]
            shares = export_shares[fuel_name].at[forward]

            # the running rate the guaranteed production adds up
            share = calculate_running_share(plant, increment, times, first_pending)
            capacity = production * increment.count * share

            operating_cost = _calculate_operating_cost(plant, increment, share, times)
            delivery_cost = calculate_export_delivery_cost(plant, shares, origin)

            capacities[fuel_name].append(capacity)
            costs[fuel_name].append(operating_cost + delivery_cost)

    for fuel_name, fuel in fuels.items():
        tier_capacities = np.reshape(capacities[fuel_name], (-1, times.size))
        tier_costs = np.reshape(costs[fuel_name], (-1, times.size))

        _write_supply_tiers(fuel.expectation, tier_capacities, tier_costs, idx)


def _calculate_operating_cost(
    plant: Plant, increment: PlantIncrement, share: FloatArray, times: FloatArray
) -> FloatArray:
    """
    Calculate the operating cost of an increment's running plants at each of the times.

    Its plants run from their delivery until decommissioning retires the oldest, so
    those running hold the ages from its youngest delivered plant on, over the share of
    its age span that runs. Each costs what a plant decided with the increment costs to
    run in that year of operation, averaged over these ages.

    Parameters
    ----------
    plant
        Plant type of the increment.
    increment
        Increment of the plant type.
    share
        Share of the increment's plants running at each of the times.
    times
        Times of the time-steps, from the current one on, in years.

    Returns
    -------
    FloatArray
        Operating cost at each of the times, in currency/t.
    """
    flow = plant.expectation.operating_cost[increment.origin]

    youngest = np.maximum(times - increment.entered, 0.0)
    oldest = youngest + share * increment.age_span

    return average_yearly_flow(flow, youngest, oldest)


def _write_supply_tiers(
    expectation: FuelExpectation, capacities: FloatArray, costs: FloatArray, idx: int
) -> None:
    """
    Write the tiers that produce at each step from the current one on.

    Parameters
    ----------
    expectation
        Expectation of the fuel.
    capacities
        Production of each tier (rows) at each step (columns), in tons/year.
    costs
        Cost of each tier (rows) at each step (columns), in currency/t.
    idx
        Current time-step index.
    """
    for t in range(capacities.shape[1]):
        is_running = capacities[:, t] > 0.0

        expectation.supply_capacity[idx + t] = capacities[is_running, t]
        expectation.supply_cost[idx + t] = costs[is_running, t]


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
