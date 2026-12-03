# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Deck-derived step-start expectations and the producers' own evolution forecast."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

import numpy as np

from navigate.simulation.fuel._profiles import (
    calculate_reserved_rate,
    calculate_running_rate,
    iterate_increments,
)
from navigate.simulation.fuel.feed import (
    calculate_constrained_uptakes,
    calculate_feed_delivery,
)
from navigate.simulation.fuel.pipeline import build_pipeline_increment
from navigate.util import MWH_TO_GJ, divide_nonzero, slice_dict

if TYPE_CHECKING:
    from collections.abc import Collection

    from navigate.core.expectations import PlantExpectation
    from navigate.core.increment import PlantIncrement
    from navigate.core.nodes.fuel import Fuel
    from navigate.core.nodes.plant import Plant
    from navigate.core.nodes.port import Port
    from navigate.core.nodes.producer import Producer
    from navigate.util.types_ import FloatArray

logger = logging.getLogger(__name__)


def calculate_port_expectations(
    ports: dict[str, Port], timeline: FloatArray, idx: int
) -> None:
    """
    Calculate each port's bunkering, handling, fuel price and shore-power expectations.

    Parameters
    ----------
    ports
        All ports in the simulation.
    timeline
        Simulation timeline, in years.
    idx
        Current time-step index.
    """
    times = timeline[idx:]

    for port in ports.values():
        _calculate_port_expectation(port, times, idx)


def calculate_export_expectations(
    producers: dict[str, Producer],
    ports: dict[str, Port],
    timeline: FloatArray,
    idx: int,
) -> None:
    """
    Calculate the share of each producer's fuels exported to each port.

    Parameters
    ----------
    producers
        All producers in the simulation.
    ports
        All ports in the simulation.
    timeline
        Simulation timeline, in years.
    idx
        Current time-step index.
    """
    times = timeline[idx:]
    fuel_names: set[str] = set()

    for producer in producers.values():
        fuel_names.update(producer.fuels)

    allowed_ports = _allowed_ports_per_fuel(ports, fuel_names)

    for producer in producers.values():
        _calculate_export_expectation(producer, allowed_ports, times, idx)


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


def _calculate_port_expectation(port: Port, times: FloatArray, idx: int) -> None:
    """Set the port's limits, costs, fuel prices and WTT, and shore-power terms."""
    expectation = port.expectation

    for key, value in port.bunkering_limits.items():
        if value is not None:
            expectation.bunkering_limit[key][idx:] = value.get(times)

    for key, value in port.handling_costs.items():
        expectation.handling_cost[key][idx:] = value.get(times)

    for key, value in port.fuel_prices.items():
        if value is not None:
            expectation.fuel_price[key][idx:] = value.get(times)

    for key, value in port.fuel_wtt.items():
        if value is not None:
            expectation.fuel_wtt[key][idx:] = value.get(times)

    availability = port.shore_power_availability.get(times)

    # convert from currency/MWh to currency/GJ, and ton/MWh to ton/GJ
    price = port.shore_power_price.get(times) / MWH_TO_GJ
    wtt: dict[str, FloatArray] = {}
    for key, value in port.shore_power_wtt.items():
        wtt[key] = value.get(times) / MWH_TO_GJ

    expectation.shore_power_availability[idx:] = availability
    expectation.shore_power_price[idx:] = price

    for key, value in wtt.items():
        expectation.shore_power_wtt[key][idx:] = value


def _calculate_export_expectation(
    producer: Producer,
    allowed_ports: dict[str, list[str]],
    times: FloatArray,
    idx: int,
) -> None:
    """
    Set the share of each of the producer's fuels exported to each port.

    A fuel goes to the ports allowing it, by the producer's export weights normalized
    over those ports, and equally among them where none of them carries a positive
    weight. The other ports take none of it.

    Parameters
    ----------
    producer
        The producer.
    allowed_ports
        Names of the ports allowing each fuel the producers make.
    times
        Future times from the simulation timeline (timeline[idx:]), in years.
    idx
        Current time-step index.
    """
    expectation = producer.expectation
    weights: dict[str, FloatArray] = {}

    for key, value in producer.export_weights.items():
        weights[key] = value.get(times)

    for fuel_name in producer.fuels:
        allowed = allowed_ports[fuel_name]

        if not allowed:
            logger.debug(
                'Fuel("%s") is not allowed for bunkering in any port. Any existing '
                "production from %s is inaccessible during bunkering.",
                fuel_name,
                producer,
            )

        shares = _calculate_export_shares(weights, allowed)

        for key, value in shares.items():
            expectation.export_share[fuel_name][key][idx:] = value


def _allowed_ports_per_fuel(
    ports: dict[str, Port], fuel_names: Collection[str]
) -> dict[str, list[str]]:
    """
    List the names of the ports allowing each fuel to be bunkered.

    Parameters
    ----------
    ports
        All ports in the simulation.
    fuel_names
        Names of the fuels.

    Returns
    -------
    dict[str, list[str]]
        Names of the ports allowing each fuel.
    """
    allowed_ports: dict[str, list[str]] = {}

    for fuel_name in fuel_names:
        allowed_ports[fuel_name] = []

        for port_name, port in ports.items():
            if port.allow_bunkering[fuel_name]:
                allowed_ports[fuel_name].append(port_name)

    return allowed_ports


def _calculate_export_shares(
    weights: dict[str, FloatArray], allowed: list[str]
) -> dict[str, FloatArray]:
    """
    Calculate the share of a producer's export to each port.

    The allowed ports share the export by their weights normalized over them, and
    equally where none of them carries a positive weight. The other ports take none.

    Parameters
    ----------
    weights
        Export weight of the producer to every port in the simulation.
    allowed
        Names of the ports sharing the export.

    Returns
    -------
    dict[str, FloatArray]
        Share of the export to every port in the simulation.
    """
    shares = {port_name: np.zeros_like(weight) for port_name, weight in weights.items()}

    if not allowed:
        return shares

    # at steps where the allowed ports carry no positive weight, they share it equally
    total = sum(weights[port_name] for port_name in allowed)
    default = 1.0 / len(allowed)

    for port_name in allowed:
        shares[port_name] = divide_nonzero(weights[port_name], total, default=default)

    return shares


def calculate_producer_evolution_expectation(
    producer: Producer, timeline: FloatArray, idx: int, *, planning_pending: bool
) -> None:
    """
    Calculate the expected future evolution of production.

    Covers existing plants, the pipeline, and newbuilds.

    Parameters
    ----------
    producer
        The producer.
    timeline
        Simulation timeline, in years.
    idx
        Current time-step index.
    planning_pending
        Whether this time-step's pipeline planning is still to run. If not, the
        plants it planned are in the pipeline, and the expected newbuilds start at
        the next time-step.
    """
    first_pending = 0 if planning_pending else 1
    times = timeline[idx:]
    plants = producer.plants
    in_service = producer.increments
    in_pipeline = producer.pipeline

    # every plant carries the same emissions, so an arbitrary one names them
    emission_names = plants[0].expectation.production_wtt.keys()
    mix = _ProductionMix((len(plants), times.size), emission_names)

    existing = _calculate_cohort_production(
        plants, in_service, mix, times, first_pending
    )
    pipeline = _calculate_cohort_production(
        plants, in_pipeline, mix, times, first_pending
    )
    guaranteed = existing + pipeline
    newbuild = _calculate_newbuild_production(
        producer, mix, guaranteed, timeline, idx, first_pending
    )
    expected = guaranteed + newbuild

    for p, plant in enumerate(plants):
        cost, wtt = mix.calculate_averages(p)

        producer.expectation.guaranteed_production[plant.name][idx:] = guaranteed[p]
        producer.expectation.expected_production[plant.name][idx:] = expected[p]
        plant.expectation.expected_production_cost[idx:] = cost

        for key, value in wtt.items():
            plant.expectation.expected_production_wtt[key][idx:] = value


class _ProductionMix:
    """Accumulate each plant's production-weighted cost and WTT over the times."""

    def __init__(self, shape: tuple[int, int], emission_names: Collection[str]) -> None:
        self.cost: FloatArray = np.zeros(shape)
        self.weight: FloatArray = np.zeros(shape)
        self.wtt: dict[str, FloatArray] = {}

        for emission_name in emission_names:
            self.wtt[emission_name] = np.zeros(shape)

    def add(
        self,
        p: int,
        production: FloatArray,
        expectation: PlantExpectation,
        origin: int,
    ) -> None:
        """Add plant `p`'s production at the cost and WTT of its decision `origin`."""
        self.cost[p] += production * expectation.levelized_production_cost[origin]
        self.weight[p] += production

        for emission_name, wtt in self.wtt.items():
            wtt[p] += production * expectation.production_wtt[emission_name][origin]

    def calculate_averages(self, p: int) -> tuple[FloatArray, dict[str, FloatArray]]:
        """Calculate plant `p`'s production-weighted average cost and WTT."""
        weight = self.weight[p]
        cost = divide_nonzero(self.cost[p], weight)

        wtt: dict[str, FloatArray] = {}
        for emission_name, values in self.wtt.items():
            wtt[emission_name] = divide_nonzero(values[p], weight)

        return cost, wtt


def _calculate_cohort_production(
    plants: list[Plant],
    cohorts: list[list[PlantIncrement]],
    mix: _ProductionMix,
    times: FloatArray,
    first_pending: int,
) -> FloatArray:
    """
    Calculate each plant's production from its increments, adding it to the mix.

    Each increment runs as pipeline delivery and decommissioning at the plant
    lifetime of each time-step move it.

    Parameters
    ----------
    plants
        Plants of the producer.
    cohorts
        Increments of each plant, all delivered or all in the pipeline.
    mix
        Production mix the increments are added to.
    times
        Times of the time-steps, from the current one on, in years.
    first_pending
        Step of the horizon from which the decommissioning is still to run.

    Returns
    -------
    FloatArray
        Production of each plant at each of the times, in tons/year.
    """
    profiles = np.zeros((len(plants), times.size))

    for p, plant, increment in iterate_increments(plants, cohorts):
        production = plant.expectation.production[increment.origin]
        profile = calculate_running_rate(
            plant, increment, production, times, first_pending
        )

        profiles[p] += profile
        mix.add(p, profile, plant.expectation, increment.origin)

    return profiles


def _calculate_newbuild_production(
    producer: Producer,
    mix: _ProductionMix,
    guaranteed: FloatArray,
    timeline: FloatArray,
    idx: int,
    first_pending: int,
) -> FloatArray:
    """
    Calculate each plant's production from the newbuilds still to be planned.

    The producer is expected to build each fuel up to its gap at delivery and to
    spread what the gaps leave of its development limit evenly over its fuels. The
    newbuilds decided at each time are added to the mix; they close the gaps of the
    times after, and the feed they reserve constrains the uptakes at those times.

    Parameters
    ----------
    producer
        The producer.
    mix
        Production mix the newbuilds are added to.
    guaranteed
        Production of each plant from its existing and pipeline increments at each of
        the times from idx on, in tons/year.
    timeline
        Simulation timeline, in years.
    idx
        Current time-step index.
    first_pending
        Step of the horizon from which the pipeline planning is still to run.

    Returns
    -------
    FloatArray
        Production of each plant at each of the times from idx on, in tons/year.
    """
    plants = producer.plants
    forward = np.s_[idx:]
    times = timeline[forward]
    jump_start = producer.jump_start.get()
    profiles = np.zeros((len(plants), times.size))
    reserved_feed = _ReservedFeed(producer, times)
    fuel_names = list(producer.fuels)
    fuel_idx = [fuel_names.index(plant.fuel.name) for plant in plants]

    # the fair-share production was measured against the producer's guaranteed
    # production then, so the production its plants gained since comes off it
    required = producer.expectation.fair_share_production
    baseline = producer.expectation.fair_share_baseline
    targets = [required[name][forward] + baseline[name][forward] for name in fuel_names]
    gaps = np.array(targets)

    for p, f in enumerate(fuel_idx):
        gaps[f] -= guaranteed[p]

    # the allowed plant types of a fuel split its newbuilds by their current uptake,
    # blended with an even split weighted by the jump start; a fuel not
    # built in the last time step splits them evenly
    limits = np.array([float(producer.allow_plants[plant.name]) for plant in plants])
    even = divide_nonzero(limits, np.bincount(fuel_idx, weights=limits)[fuel_idx])
    current = limits * producer.current_uptake
    fuel_current = np.bincount(fuel_idx, weights=current)[fuel_idx]
    built = np.where(fuel_current > 0.0, divide_nonzero(current, fuel_current), even)
    intra_shares = (1.0 - jump_start) * built + jump_start * even
    spare_uptakes = divide_nonzero(intra_shares, np.sum(intra_shares))

    # the newbuilds of a time-step whose planning has run are in the pipeline
    for t in range(first_pending, times.size):
        time = times[t]
        origin = idx + t
        time_step = timeline[origin] - timeline[origin - 1]
        development = producer.maximum_development.get(time) * time_step

        # the production of a plant is locked when it is decided, not when it is
        # delivered, so it is read at time 't'
        outputs = np.array([plant.expectation.production[origin] for plant in plants])
        fuel_gaps = np.zeros(len(plants))

        for p, plant in enumerate(plants):
            delivery = time + plant.lead_time.get(time)
            fuel_gaps[p] = max(np.interp(delivery, times, gaps[fuel_idx[p]]), 0.0)

        # as in planning, a fuel's gap is filled at its plant types' split, so it is
        # read as plants of the output that split averages to
        fuel_output = np.bincount(fuel_idx, weights=intra_shares * outputs)[fuel_idx]
        newbuilds = divide_nonzero(intra_shares * fuel_gaps, fuel_output)

        # the fuels share the development their gaps leave evenly, so that supply
        # is expected beyond the demand and the demand can grow into it
        newbuilds += max(development - np.sum(newbuilds), 0.0) * spare_uptakes
        uptakes = divide_nonzero(newbuilds, np.sum(newbuilds))
        consumption = slice_dict(reserved_feed.reserved, t)
        constrained_uptakes = calculate_constrained_uptakes(
            producer, uptakes, development, limits, origin, consumption
        )

        for p, plant in enumerate(plants):
            count = development * constrained_uptakes[p]
            increment = build_pipeline_increment(plant, count, time, time_step, origin)

            profile = calculate_running_rate(
                plant, increment, outputs[p], times, first_pending
            )
            profiles[p] += profile
            gaps[fuel_idx[p]] -= profile
            mix.add(p, profile, plant.expectation, origin)
            reserved_feed.add(plant, increment, t)

    return profiles


class _ReservedFeed:
    """Accumulate the feed the newbuilds reserve, per constrained feed."""

    def __init__(self, producer: Producer, times: FloatArray) -> None:
        self.times = times
        self.deliveries: dict[str, FloatArray] = {}
        self.reserved: dict[str, FloatArray] = {}

        for feed_name, limit in producer.feed_limits.items():
            if limit is None:
                continue

            delivery = calculate_feed_delivery(producer, feed_name, times)
            if delivery is not None:
                self.deliveries[feed_name] = delivery
                self.reserved[feed_name] = np.zeros_like(times)

    def add(self, plant: Plant, increment: PlantIncrement, t: int) -> None:
        """Reserve the feed of an increment of `plant` from its decision, the `t`-th."""
        times = self.times[t:]
        expectation = plant.expectation
        origin = increment.origin
        production = expectation.production[origin]

        for feed_name, delivery in self.deliveries.items():
            conversion = expectation.feed_conversion[feed_name][origin]
            feed = production * conversion

            reserved = calculate_reserved_rate(
                plant, increment, feed, times, 0, delivery[t:]
            )
            self.reserved[feed_name][t:] += reserved
