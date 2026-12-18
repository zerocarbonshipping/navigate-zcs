# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Add the constraints that the fuel spent on a leg is on board when it starts."""

from __future__ import annotations

from typing import TYPE_CHECKING

from navigate.simulation.bunker._build import add_constraint

if TYPE_CHECKING:
    from navigate.core.nodes.vessel import Vessel
    from navigate.simulation.bunker._date_block import DateBlock
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm


def add_mass_sufficient_constraints(
    alg: BunkerAlgorithm, block: DateBlock, vessel: Vessel
) -> None:
    r"""
    Add the constraints that fuel spent on a leg is on board when the leg starts.

    For each usable fuel f and tank stop i (vessel index omitted):

        \varphi m_{i,f} >= \sum_{e} \sum_{c} x_{c,f,i,e}

    where m is the fuel mass in the tanks of the type's vessels when departing stop
    i on one voyage, \varphi the voyages a vessel sails a year, and x the annual
    fuel mass the type's converter c spends at sea on leg (i, e), summed over the
    legs departing i (``_vessel_totals``). Tank levels are per voyage while spend
    is annual, hence the scaling by \varphi.

    Parameters
    ----------
    alg
        The algorithm instance.
    block
        The date block.
    vessel
        Vessel whose constraints are added.
    """
    v = vessel.name
    route = vessel.route
    voyages = vessel.expectation.voyages[block.idx]

    tank_stops = route.get_tank_stops()
    tank_departures = [(i, e) for i, e in route.get_legs() if i in tank_stops]

    rows = block.mass_sufficient
    mass_tank = block.mass_tank
    spend_sea = block.spend_sea
    model = alg.model

    for f, converters in vessel.converters_per_fuel.items():
        for i, e in tank_departures:
            key = (v, i, f)
            constraint = add_constraint(
                alg, block, rows, key, ">=", "mass_sufficient", route
            )

            model.set_coefficient(constraint, mass_tank[v, i, f], voyages)

            for c in converters:
                model.set_coefficient(constraint, spend_sea[v, c, f, i, e], -1.0)
