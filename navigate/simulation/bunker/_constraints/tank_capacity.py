# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Update the constraints that the fuel stored in each tank fits its volume."""

from __future__ import annotations

from typing import TYPE_CHECKING

from navigate.simulation.bunker._build import get_constraint
from navigate.simulation.bunker._moved_work import (
    get_moved_work,
    set_moved_work_coefficients,
)

if TYPE_CHECKING:
    from navigate.core.nodes.fuel import Fuel
    from navigate.core.nodes.vessel import Vessel
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm


def update_tank_capacity_constraints(alg: BunkerAlgorithm, vessel: Vessel) -> None:
    r"""
    Update the constraints that the fuel stored in each tank fits its volume.

    For each tank stop p and tank t (vessel index omitted):

        \sum_{f in fuels(t)} m_{p,f} / \rho_f <= size_t

    where m is the fuel mass in tank when departing stop p, \rho the fuel mass
    density, and fuels(t) the usable fuels matching the tank's fuel types. A tank
    stores every such fuel, so it is their combined volume that the tank bounds.

    m is the stock per voyage of the n_op voyages the operating point sails in a
    year (mass_conservation). A vessel type that can move work to speed bins sails
    the same work in n_op (1 - \sum_k w_k / D) + \sum_k t_k n_k w_k / D voyages,
    with n_k the voyages a year of bin k, so a voyage carries a smaller or larger
    stock than m: the moved work's terms on the left-hand side scale the size by
    those voyages against n_op (_moved_work).

    Parameters
    ----------
    alg
        The algorithm instance.
    vessel
        Vessel whose constraints are updated.
    """
    v = vessel.name
    tanks = vessel.tanks
    route = vessel.route
    tank_stops = route.get_tank_stops()

    moved = get_moved_work(alg, vessel)
    voyages = vessel.expectation.voyages[alg.idx]

    volume_per_ton: dict[str, dict[str, float]] = {}

    for t, fuels in vessel.fuels_per_tank.items():
        volume_per_ton[t] = _calculate_volume_per_ton(fuels)

    rows = alg.tank_capacity
    mass_tank = alg.mass_tank
    model = alg.model

    for p in tank_stops:
        for tank in tanks:
            t = tank.name
            key = (v, p, t)
            constraint = get_constraint(alg, rows, key, "<=", "tank_capacity", route)
            size = tank.volume.get()
            model.set_rhs(constraint, size)

            for f, coefficient in volume_per_ton[t].items():
                model.set_coefficient(constraint, mass_tank[v, p, f], coefficient)

            if moved is not None:
                size_bins = size * moved.bins.voyages / voyages
                set_moved_work_coefficients(alg, constraint, moved, size_bins, size)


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
