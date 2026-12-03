# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
Bunker supply and WTT of each fuel at each port.

The supply guaranteed production brings to each port is calculated here too.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, NamedTuple

import numpy as np

from navigate.util import divide_nonzero

if TYPE_CHECKING:
    from navigate.core.nodes.emission import Emission
    from navigate.core.nodes.fuel import Fuel
    from navigate.core.nodes.plant import Plant
    from navigate.core.nodes.port import Port
    from navigate.core.nodes.producer import Producer
    from navigate.util.types_ import FloatArray, FloatLike


class _ImportTotals(NamedTuple):
    """Supply of each fuel at each port and its supply-weighted WTT."""

    supplies: dict[str, dict[str, FloatArray]]
    wtts: dict[tuple[str, str], dict[str, FloatArray]]


def calculate_fuel_import_to_ports(
    ports: dict[str, Port],
    producers: dict[str, Producer],
    emissions: dict[str, Emission],
    fuels: dict[str, Fuel],
    timeline: FloatArray,
    idx: int,
) -> None:
    """
    Set the bunker WTT per port from liquid-market and producer imports, with supply.

    Parameters
    ----------
    ports
        All ports in the simulation.
    producers
        All producers in the simulation.
    emissions
        All emissions in the simulation.
    fuels
        All fuels in the simulation.
    timeline
        Simulation timeline, in years.
    idx
        Current time-step index.
    """
    liquid_fuels: dict[str, Fuel] = {}
    production_fuels: dict[str, Fuel] = {}

    for fuel_name, fuel in fuels.items():
        if fuel.liquid_market:
            liquid_fuels[fuel_name] = fuel
        else:
            production_fuels[fuel_name] = fuel

    _calculate_import_from_liquid_market(ports, emissions, liquid_fuels, timeline, idx)
    _calculate_import_from_producers(
        ports, producers, emissions, production_fuels, timeline, idx
    )


def calculate_guaranteed_bunker_supply(
    ports: dict[str, Port],
    producers: dict[str, Producer],
    fuels: dict[str, Fuel],
    timeline: FloatArray,
    idx: int,
) -> dict[tuple[str, str], FloatArray]:
    """
    Calculate the supply of each producer fuel at each port from guaranteed production.

    The production of the plants in service and in the pipeline reaches the ports by
    the producers' export shares, aligned with the ports' bunkering limits.

    Parameters
    ----------
    ports
        All ports in the simulation.
    producers
        All producers in the simulation.
    fuels
        All fuels in the simulation which do not belong to a liquid market.
    timeline
        Simulation timeline, in years.
    idx
        Current time-step index.

    Returns
    -------
    dict[tuple[str, str], FloatArray]
        Supply of each fuel at each port from idx on, by port and fuel, in tons/year.
    """
    forward = np.s_[idx:]
    times = timeline[forward]
    imports = {fuel_name: _allocate_per_port(ports, times) for fuel_name in fuels}

    for producer in producers.values():
        expectation = producer.expectation

        for plant in producer.plants:
            fuel_name = plant.fuel.name
            production = expectation.guaranteed_production[plant.name][forward]
            shares = expectation.export_share[fuel_name].at[forward]

            for port_name, share in shares.items():
                imports[fuel_name][port_name] += production * share

    supply = {}

    for fuel_name, fuel_imports in imports.items():
        aligned = _align_with_bunkering_limits(fuel_imports, ports, fuel_name, forward)

        for port_name, port_supply in aligned.items():
            supply[port_name, fuel_name] = port_supply

    return supply


def _calculate_import_from_liquid_market(
    ports: dict[str, Port],
    emissions: dict[str, Emission],
    fuels: dict[str, Fuel],
    timeline: FloatArray,
    idx: int,
) -> None:
    """
    Set the bunker WTT at each port of fuels drawn from a liquid market, with supply.

    A liquid-market fuel is never short of supply, so a port offers as much as it may
    bunker: its bunkering limit, unlimited where none is declared.

    Parameters
    ----------
    ports
        All ports in the simulation.
    emissions
        All emissions in the simulation.
    fuels
        All fuels in the simulation which belong to a liquid market.
    timeline
        Simulation timeline, in years.
    idx
        Current time-step index.
    """
    forward = np.s_[idx:]
    zeros = np.zeros_like(timeline[forward])
    zero_wtts = dict.fromkeys(emissions, zeros)

    for port in ports.values():
        for fuel_name in fuels:
            allowed = port.allow_bunkering[fuel_name]
            limit = port.expectation.bunkering_limit[fuel_name][idx]

            bunker_wtts = _calculate_bunker_wtts(port, fuel_name, zero_wtts, forward)
            bunker_supply = limit if allowed else 0.0

            _set_bunker_wtts(port, fuel_name, bunker_wtts, idx)
            _record_bunker_wtts(port, fuel_name, bunker_wtts, allowed, idx)

            if np.isfinite(bunker_supply):
                port.results.bunker_supply_mass[fuel_name][idx] = bunker_supply


def _calculate_import_from_producers(
    ports: dict[str, Port],
    producers: dict[str, Producer],
    emissions: dict[str, Emission],
    fuels: dict[str, Fuel],
    timeline: FloatArray,
    idx: int,
) -> None:
    """
    Set the supply-weighted bunker WTT at each port of producer fuels, with supply.

    Parameters
    ----------
    ports
        All ports in the simulation.
    producers
        All producers in the simulation.
    emissions
        All emissions in the simulation.
    fuels
        All fuels in the simulation which do not belong to a liquid market.
    timeline
        Simulation timeline, in years.
    idx
        Current time-step index.
    """
    forward = np.s_[idx:]

    supplies, wtt_totals = _calculate_import_totals(
        ports, producers, emissions, fuels, timeline, idx
    )

    # the WTT is averaged before the supply is aligned with the bunkering limits; the
    # alignment reroutes supply equally from each plant, so keeps it
    for fuel_name in fuels:
        for port_name, port in ports.items():
            supply = supplies[fuel_name][port_name]
            supplied = supply[0] > 0.0
            wtts: dict[str, FloatArray] = {}

            for emission_name in emissions:
                total = wtt_totals[fuel_name, emission_name][port_name]
                wtts[emission_name] = divide_nonzero(total, supply)

            bunker_wtts = _calculate_bunker_wtts(port, fuel_name, wtts, forward)

            _set_bunker_wtts(port, fuel_name, bunker_wtts, idx)
            _record_bunker_wtts(port, fuel_name, bunker_wtts, supplied, idx)

    for fuel_name in fuels:
        imports = supplies[fuel_name]
        aligned = _align_with_bunkering_limits(imports, ports, fuel_name, forward)

        for port_name, port in ports.items():
            port.results.bunker_supply_mass[fuel_name][idx] = aligned[port_name][0]


def _calculate_import_totals(
    ports: dict[str, Port],
    producers: dict[str, Producer],
    emissions: dict[str, Emission],
    fuels: dict[str, Fuel],
    timeline: FloatArray,
    idx: int,
) -> _ImportTotals:
    """
    Sum the supply each port imports from every plant, and its weighted WTT.

    A plant's production goes to each port by the producer's export share of its fuel.

    Parameters
    ----------
    ports
        All ports in the simulation.
    producers
        All producers in the simulation.
    emissions
        All emissions in the simulation.
    fuels
        All fuels in the simulation which do not belong to a liquid market.
    timeline
        Simulation timeline, in years.
    idx
        Current time-step index.

    Returns
    -------
    _ImportTotals
        The supply of each fuel at each port, with its supply-weighted WTT.
    """
    forward = np.s_[idx:]
    times = timeline[forward]

    supplies = {}
    wtts = {}

    for fuel_name in fuels:
        supplies[fuel_name] = _allocate_per_port(ports, times)

        for emission_name in emissions:
            wtts[fuel_name, emission_name] = _allocate_per_port(ports, times)

    for producer in producers.values():
        expectation = producer.expectation

        for plant in producer.plants:
            fuel_name = plant.fuel.name
            production = expectation.expected_production[plant.name][forward]
            shares = expectation.export_share[fuel_name].at[forward]

            for port_name, share in shares.items():
                supply = production * share
                delivered_wtts = _calculate_delivered_wtts(plant, port_name, forward)

                supplies[fuel_name][port_name] += supply

                for emission_name, delivered_wtt in delivered_wtts.items():
                    wtts[fuel_name, emission_name][port_name] += supply * delivered_wtt

    return _ImportTotals(supplies, wtts)


def _allocate_per_port(
    ports: dict[str, Port], times: FloatArray
) -> dict[str, FloatArray]:
    """Allocate a zero value at each of the times for each port."""
    return {port_name: np.zeros_like(times) for port_name in ports}


def _calculate_delivered_wtts(
    plant: Plant, port_name: str, forward: slice
) -> dict[str, FloatLike]:
    """
    Calculate the expected WTT per emission of a plant's fuel delivered to a port.

    Parameters
    ----------
    plant
        The plant.
    port_name
        Name of the port.
    forward
        Slice of the timeline from the current time step onwards.

    Returns
    -------
    dict[str, FloatLike]
        Production plus delivery WTT per emission in the simulation, in t/t.
    """
    expectation = plant.expectation
    wtts: dict[str, FloatLike] = {}

    for emission_name, production_wtt in expectation.expected_production_wtt.items():
        delivery_wtt = expectation.delivery_wtt[port_name, emission_name][forward]
        wtts[emission_name] = production_wtt[forward] + delivery_wtt

    return wtts


def _set_bunker_wtts(
    port: Port, fuel_name: str, bunker_wtts: dict[str, FloatArray], idx: int
) -> None:
    """
    Set the port's expected bunker WTT of a fuel from the time step on.

    Parameters
    ----------
    port
        The port.
    fuel_name
        Name of the fuel.
    bunker_wtts
        Bunker WTT per emission, in t/t.
    idx
        Current time-step index.
    """
    for key, value in bunker_wtts.items():
        port.expectation.bunker_wtt[fuel_name, key][idx:] = value


def _record_bunker_wtts(
    port: Port,
    fuel_name: str,
    bunker_wtts: dict[str, FloatArray],
    offered: bool,
    idx: int,
) -> None:
    """
    Write the bunker WTT of a fuel at the time step to the port's results.

    They are 0 where the port does not offer the fuel. The import runs before each
    bunkering run of the step and each overwrites the entry, so the last decides it.

    Parameters
    ----------
    port
        The port.
    fuel_name
        Name of the fuel.
    bunker_wtts
        Bunker WTT per emission from the time step on, in t/t.
    offered
        Whether the port offers the fuel at the time step.
    idx
        Current time-step index.
    """
    for key, value in bunker_wtts.items():
        port.results.bunker_wtt[fuel_name, key][idx] = value[0] if offered else 0.0


def _calculate_bunker_wtts(
    port: Port, fuel_name: str, fallbacks: dict[str, FloatArray], forward: slice
) -> dict[str, FloatArray]:
    """
    Calculate the bunker WTT per emission, the port's fuel WTT where set.

    Parameters
    ----------
    port
        The port.
    fuel_name
        Name of the fuel.
    fallbacks
        WTT per emission where the port sets no fuel WTT, in t/t.
    forward
        Slice of the timeline from the current time step onwards.

    Returns
    -------
    dict[str, FloatArray]
        Bunker WTT per emission, in t/t.
    """
    wtts = {}

    for emission_name, fallback in fallbacks.items():
        key = (fuel_name, emission_name)
        port_wtt = port.expectation.fuel_wtt[key][forward]
        is_set = port.fuel_wtt[key] is not None
        wtts[emission_name] = port_wtt if is_set else fallback

    return wtts


def _align_with_bunkering_limits(
    imports: dict[str, FloatArray],
    ports: dict[str, Port],
    fuel_name: str,
    forward: slice,
) -> dict[str, FloatArray]:
    """
    Align one fuel's import to each port with the port's bunkering limit.

    A port over its limit is trimmed to it, and the freed surplus fills the deficit of
    the ports under their limit, in proportion to it. What surplus the deficits
    cannot absorb is split equally across the ports without a limit, and dropped
    where there are none. A port without import neither gives up nor receives fuel,
    so the aligned imports break with the producers' export shares.

    A port keeps the price and WTT of its import, on the assumption that the
    adjustment is rerouted equally from each of its supplying plants; a port without
    import receives none, as no delivery prices it.

    Parameters
    ----------
    imports
        Import of the fuel to each port, in tons/year.
    ports
        All ports in the simulation.
    fuel_name
        Name of the fuel.
    forward
        Slice of the timeline from the current time step onwards.

    Returns
    -------
    dict[str, FloatArray]
        Import of the fuel to each port within its bunkering limit, in tons/year.
    """
    surplus = {}
    deficit = {}
    unlimited = {}

    for port_name, port in ports.items():
        imported = imports[port_name]
        limit = port.expectation.bunkering_limit[fuel_name][forward]

        has_limit = np.isfinite(limit)
        has_import = imported > 0.0
        gap = imported - limit

        surplus[port_name] = np.where(has_limit & (gap > 0.0), gap, 0.0)
        deficit[port_name] = np.where(has_limit & (gap <= 0.0) & has_import, -gap, 0.0)
        unlimited[port_name] = ~has_limit & has_import

    total_surplus = np.sum(list(surplus.values()), axis=0)
    total_deficit = np.sum(list(deficit.values()), axis=0)
    unlimited_count = np.sum(list(unlimited.values()), axis=0)

    absorbed = np.minimum(total_surplus, total_deficit)
    remaining = total_surplus - absorbed
    unlimited_share = divide_nonzero(remaining, unlimited_count)

    aligned = {}

    for port_name, imported in imports.items():
        received = divide_nonzero(deficit[port_name], total_deficit) * absorbed
        spread = np.where(unlimited[port_name], unlimited_share, 0.0)
        aligned[port_name] = imported - surplus[port_name] + received + spread

    return aligned
