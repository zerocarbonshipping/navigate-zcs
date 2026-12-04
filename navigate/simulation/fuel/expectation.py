# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""The expectations of ports and producers derived from the deck's inputs alone."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

import numpy as np

from navigate.util import MWH_TO_GJ, divide_nonzero

if TYPE_CHECKING:
    from collections.abc import Collection

    from navigate.core.nodes.port import Port
    from navigate.core.nodes.producer import Producer
    from navigate.util.types_ import FloatArray

logger = logging.getLogger(__name__)


def calculate_port_expectations(
    ports: dict[str, Port], timeline: FloatArray, idx: int
) -> None:
    """
    Calculate each port's limits, costs, fuel prices, WTT and shore-power terms.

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


def _calculate_port_expectation(port: Port, times: FloatArray, idx: int) -> None:
    """Set the port's limits, costs, fuel prices, WTT and shore-power terms."""
    expectation = port.expectation

    for key, value in port.bunkering_limits.items():
        if value is not None:
            expectation.bunkering_limit[key][idx:] = value.get(times)

    for key, value in port.handling_costs.items():
        expectation.handling_cost[key][idx:] = value.get(times)

    for key, value in port.fuel_prices.items():
        if value is not None:
            expectation.fuel_price[key][idx:] = value.get(times)

    # a WTT the port sets is the one bunkered there; the fuel's market sets the rest
    for key, value in port.fuel_wtt.items():
        if value is not None:
            expectation.fuel_wtt[key][idx:] = value.get(times)
            expectation.bunker_wtt[key][idx:] = expectation.fuel_wtt[key][idx:]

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
