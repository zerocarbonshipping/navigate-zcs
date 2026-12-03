# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Each producer's development potential, and its share of each fuel's entry demand."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from navigate.core.nodes.fuel import Fuel
    from navigate.core.nodes.plant import Plant
    from navigate.core.nodes.producer import Producer


def calculate_development_potential(
    producer: Producer, time_step: float, idx: int
) -> None:
    """
    Calculate the development potential of the producer per fuel.

    Parameters
    ----------
    producer
        The producer.
    time_step
        Current time-step size, in years.
    idx
        Current time-step index.
    """
    development = producer.maximum_development.get() * time_step

    potential = dict.fromkeys(producer.fuels, 0.0)

    for plant in producer.plants:
        if not producer.allow_plants[plant.name]:
            continue

        newbuilds = _calculate_feasible_newbuilds(producer, plant, development, idx)

        # a Python float, as a builtin sum() adds up the development potentials
        production = float(plant.expectation.production[idx])
        potential[plant.fuel.name] += newbuilds * production

    for key, value in potential.items():
        producer.expectation.development_potential[key] = value


def _calculate_feasible_newbuilds(
    producer: Producer, plant: Plant, development: float, idx: int
) -> float:
    """
    Calculate the plants a producer can develop that its constrained feeds can supply.

    Parameters
    ----------
    producer
        The producer.
    plant
        Plant type to develop.
    development
        Number of plants the producer may develop over the time step.
    idx
        Current time-step index.

    Returns
    -------
    float
        Number of the plants the producer can develop within its feed constraints.
    """
    expectation = producer.expectation
    newbuilds = development

    for feed_name, limit in producer.feed_limits.items():
        if limit is None:
            continue

        consumption = expectation.plant_feed_consumption[plant.name, feed_name]

        if consumption == 0.0:
            continue

        # a Python float, as the newbuilds reach the builtin sum() of the potentials
        gap = float(expectation.feed_gap[feed_name][idx])
        newbuilds = min(newbuilds, gap / consumption)

    return newbuilds


def calculate_entry_demand_shares(
    producers: dict[str, Producer], fuels: dict[str, Fuel], idx: int
) -> None:
    """
    Calculate each producer's share of each fuel's entry demand.

    A fuel's entry demand is what the expected bunkering would buy, at a price that
    pays for a new plant, beyond the plants in service and in the pipeline. The
    producers able to make the fuel share it by their development potential.

    Parameters
    ----------
    producers
        All producers in the simulation.
    fuels
        All fuels in the simulation not traded on a liquid market.
    idx
        Current time-step index.
    """
    for fuel_name in fuels:
        shares = _calculate_potential_shares(producers, fuel_name)

        for producer_name, share in shares.items():
            producer = producers[producer_name]

            producer.expectation.entry_demand_share[fuel_name] = share
            producer.results.entry_demand_share[fuel_name][idx] = share


def _calculate_potential_shares(
    producers: dict[str, Producer], fuel_name: str
) -> dict[str, float]:
    """
    Calculate each producer's share of the total development potential of a fuel.

    Parameters
    ----------
    producers
        All producers in the simulation.
    fuel_name
        Name of the fuel.

    Returns
    -------
    dict[str, float]
        Share of each producer able to produce the fuel, zero for all when no
        producer has any potential.
    """
    potentials: dict[str, float] = {}

    for producer_name, producer in producers.items():
        if not producer.can_produce(fuel_name):
            continue

        potential = producer.expectation.development_potential[fuel_name]
        potentials[producer_name] = potential

    total = sum(potentials.values())

    if total == 0.0:
        return dict.fromkeys(potentials, 0.0)

    return {name: potential / total for name, potential in potentials.items()}
