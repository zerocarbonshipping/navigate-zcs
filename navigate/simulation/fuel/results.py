# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""The plant, producer and port results written at each time step."""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from navigate.simulation.fuel._profiles import iterate_increments
from navigate.util import average_yearly_flow

if TYPE_CHECKING:
    from navigate.core.nodes.plant import Plant
    from navigate.core.nodes.port import Port
    from navigate.core.nodes.producer import Producer
    from navigate.util.types_ import FloatArray, IntArray


def record_plant_results(plant: Plant, idx: int) -> None:
    """
    Write the cost, WTT and capex factor of the plant invested in at the step.

    The cost is a plant's at a site of factor 1; the factor is the next plant's, from
    the sites left after the step's orders.

    Parameters
    ----------
    plant
        The plant.
    idx
        Current time-step index.
    """
    expectation = plant.expectation
    results = plant.results

    cost = expectation.levelized_production_cost[idx]
    results.investment_cost[idx] = cost
    results.site_capex_factor[idx] = _get_next_capex_factor(plant, idx)

    for emission_name, wtt in expectation.production_wtt.items():
        results.investment_wtt[emission_name][idx] = wtt[idx]


def _get_next_capex_factor(plant: Plant, idx: int) -> float:
    """
    Return the capex factor of a type's next plant, its cheapest tier's with sites left.

    The factors never fall, so the first tier with sites left is the cheapest. A full
    tier has exact zero left (``commit_orders``).

    Parameters
    ----------
    plant
        The plant type.
    idx
        Current time-step index.

    Returns
    -------
    float
        The factor on the capital cost of the next plant, NaN where every tier is
        full.
    """
    rooms = plant.expectation.site_room.at[idx]

    for factor, room in zip(plant.site_capex_factor, rooms, strict=True):
        if room > 0.0:
            return factor

    return np.nan


def record_producer_results(producer: Producer, timeline: FloatArray, idx: int) -> None:
    """
    Write the producer's production, feed use, tied capital and EPC sector's results.

    Its plants' results take the average cost and WTT of the fuel they produce at the
    step.

    Parameters
    ----------
    producer
        The producer.
    timeline
        Simulation timeline, in years.
    idx
        Current time-step index.
    """
    _transfer_feed_constraints(producer, idx)
    _transfer_production_and_feed_mass(producer, idx)
    _transfer_plant_tied_capital(producer, timeline[idx], idx)
    _transfer_instantaneous_production(producer.plants, idx)
    _transfer_epc_sector(producer, idx)


def _transfer_epc_sector(producer: Producer, idx: int) -> None:
    """
    Transfer the EPC sector's capacity, and its investment and slot price foreseen.

    A producer without an EPC sector, its EpcCapacity INF or 0, has no results of
    one.

    Parameters
    ----------
    producer
        The producer.
    idx
        Current time-step index.
    """
    if producer.epc_sector is None:
        return

    expectation = producer.expectation
    results = producer.results

    results.epc_capacity[idx] = expectation.epc_capacity[idx]
    results.epc_investment[idx] = expectation.epc_investment[idx]
    results.epc_slot_price[idx] = expectation.epc_slot_price[idx]


def _transfer_feed_constraints(producer: Producer, idx: int) -> None:
    """
    Transfer the current feed constraints to the results.

    Parameters
    ----------
    producer
        The producer.
    idx
        Current time-step index.
    """
    for feed_name, limit in producer.feed_limits.items():
        if limit is not None:
            producer.results.feed_constraint[feed_name][idx] = limit.get()


def _transfer_production_and_feed_mass(producer: Producer, idx: int) -> None:
    """
    Transfer the fuel produced and feed used per plant, weighted by its increments.

    Parameters
    ----------
    producer
        The producer.
    idx
        Current time-step index.
    """
    results = producer.results

    for plant, increments in zip(producer.plants, producer.increments, strict=True):
        if not increments:
            continue

        origins = np.array([increment.origin for increment in increments])
        counts = np.array([increment.count for increment in increments])

        production_per_plant = plant.expectation.production[origins]
        production = np.sum(production_per_plant * counts)
        feed_masses = _calculate_feed_masses(plant, counts, origins)

        results.production_mass[plant.fuel.name][idx] += production

        for key, value in feed_masses.items():
            results.feed_mass[key][idx] += value


def _calculate_feed_masses(
    plant: Plant, counts: FloatArray, origins: IntArray
) -> dict[str, float]:
    """
    Calculate the feed mass a set of increments of a plant type uses, per feed.

    Production and feed use are those of when the plants were decided.

    Parameters
    ----------
    plant
        The plant type of the increments.
    counts
        Number of plants in each increment.
    origins
        Time-step index at which each increment was decided.

    Returns
    -------
    dict[str, float]
        Feed mass per feed name, in tons/year.
    """
    production = plant.expectation.production[origins]
    conversions = plant.expectation.feed_conversion.at[origins]

    feed_masses: dict[str, float] = {}
    for feed_name, conversion in conversions.items():
        feed_masses[feed_name] = np.sum(production * conversion * counts)

    return feed_masses


def _transfer_plant_tied_capital(producer: Producer, time: float, idx: int) -> None:
    """
    Transfer the remaining tied-up capital per plant increment.

    An increment ties up the capital of a plant decided when it was, times the factor
    of its site tiers, averaged over the ages of its plants since delivery.

    Parameters
    ----------
    producer
        The producer.
    time
        Current time, in years.
    idx
        Current time-step index.
    """
    results = producer.results

    for _, plant, increment in iterate_increments(producer.plants, producer.increments):
        youngest = increment.youngest_age(time)
        oldest = increment.oldest_age(time)

        tied_capital_flow = plant.expectation.tied_capital[increment.origin]
        tied_capital = average_yearly_flow(tied_capital_flow, youngest, oldest)

        capital = tied_capital * increment.capex_factor
        results.plant_tied_capital[idx] += capital * increment.count


def _transfer_instantaneous_production(plants: list[Plant], idx: int) -> None:
    """
    Transfer the average cost and WTT of the fuel each plant type produces at the step.

    A plant type producing nothing at the step has no average and stays missing.

    Parameters
    ----------
    plants
        The producer's plant types.
    idx
        Current time-step index.
    """
    for plant in plants:
        expectation = plant.expectation
        results = plant.results

        results.instantaneous_cost[idx] = expectation.average_production_cost[idx]

        for key, value in expectation.average_production_wtt.items():
            results.instantaneous_wtt[key][idx] = value[idx]


def record_port_results(port: Port, idx: int) -> None:
    """
    Write the port's bunkering permissions and limits to its results.

    Parameters
    ----------
    port
        The port.
    idx
        Current time-step index.
    """
    results = port.results

    for key, value in port.allow_bunkering.items():
        results.bunkering_allowed[key][idx] = value

    for key, value in port.bunkering_limits.items():
        if value is not None:
            results.bunkering_limit_mass[key][idx] = value.get()
