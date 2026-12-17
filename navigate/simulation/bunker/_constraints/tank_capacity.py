# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Add the constraints that the fuel stored in each tank fits its volume."""

from __future__ import annotations

from typing import TYPE_CHECKING

from navigate.simulation.bunker._build import add_constraint

if TYPE_CHECKING:
    from navigate.core.nodes.fuel import Fuel
    from navigate.core.nodes.vessel import Vessel
    from navigate.simulation.bunker._year_block import YearBlock
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm


def add_tank_capacity_constraints(
    alg: BunkerAlgorithm, block: YearBlock, vessel: Vessel
) -> None:
    r"""
    Add the constraints that the fuel stored in each tank fits its volume.

    For each tank stop p and tank t (vessel index omitted):

        \sum_{f in fuels(t)} m_{p,f} / \rho_f <= n size_t

    where m is the fuel mass in the tanks of the type's vessels when departing stop
    p, \rho the fuel mass density, n the type's count and fuels(t) the usable fuels
    matching the tank's fuel types. A tank stores every such fuel, so it is their
    combined volume that the tank bounds.

    The work a vessel type moves to speed bins has no term here. Only a LINER has
    tank stops, its voyage carries the same cargo at every speed and the work is
    fixed, so every mix of bins sails the voyages of the operating point. m is then
    the type's stock on the mix's average voyage: a year sailed at two bins is held
    to the tank on their average, not at the faster of the two.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The year block.
    vessel
        Vessel whose constraints are added.
    """
    v = vessel.name
    tanks = vessel.tanks
    route = vessel.route
    count = block.counts[v]
    tank_stops = route.get_tank_stops()

    volume_per_ton: dict[str, dict[str, float]] = {}

    for t, fuels in vessel.fuels_per_tank.items():
        volume_per_ton[t] = _calculate_volume_per_ton(fuels)

    rows = block.tank_capacity
    mass_tank = block.mass_tank
    model = alg.model

    for p in tank_stops:
        for tank in tanks:
            t = tank.name
            key = (v, p, t)
            constraint = add_constraint(
                alg, block, rows, key, "<=", "tank_capacity", route
            )
            model.set_rhs(constraint, count * tank.volume.get())

            for f, coefficient in volume_per_ton[t].items():
                model.set_coefficient(constraint, mass_tank[v, p, f], coefficient)


def _calculate_volume_per_ton(fuels: dict[str, Fuel]) -> dict[str, float]:
    """
    Calculate the volume a ton of each fuel a tank stores takes up.

    Parameters
    ----------
    fuels
        The fuels the tank stores, keyed by name.

    Returns
    -------
    dict[str, float]
        Inverse mass density per fuel name, in m3/t.
    """
    volume_per_ton: dict[str, float] = {}

    for fuel_name, fuel in fuels.items():
        volume_per_ton[fuel_name] = 1.0 / fuel.mass_density.get()

    return volume_per_ton
