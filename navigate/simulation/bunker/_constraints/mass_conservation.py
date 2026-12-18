# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Add the constraints balancing tank fuel mass from tank stop to tank stop."""

from __future__ import annotations

from typing import TYPE_CHECKING

from navigate.simulation.bunker._build import add_constraint

if TYPE_CHECKING:
    from navigate.core.nodes.vessel import Vessel
    from navigate.simulation.bunker._date_block import DateBlock
    from navigate.simulation.bunker.bunker_algorithm import BunkerAlgorithm


def add_mass_conservation_constraints(
    alg: BunkerAlgorithm, block: DateBlock, vessel: Vessel
) -> None:
    r"""
    Add the constraints that balance tank fuel mass from tank stop to tank stop.

    The tank legs of a route chain its tank stops 0, ..., N-1 in order. For each
    usable fuel f and tank stop p > 0 (vessel index omitted):

        \varphi m_{p,f} = \varphi m_{p-1,f} + b_{p,f} - \sum_{c} x_{c,f,(p-1,p)}
        - \sum_{c} y_{c,f,p}

    and for the first tank stop \varphi m_{0,f} = b_{0,f} - \sum_{c} y_{c,f,0}, i.e.
    the tank starts and ends the voyage empty. Here m is the fuel mass in the tanks
    of the type's vessels when departing a stop on one voyage, \varphi the voyages a
    vessel sails a year, b the annual fuel mass the type bunkers at the stop, x the
    annual mass its converter c spends at sea on the tank leg into p, and y the
    annual mass converter c spends in port (``_vessel_totals``). Ties tank levels to
    bunkering and spend so fuel is only spent after it was bunkered earlier on the
    voyage.

    No row debits a leg that is not a tank leg, such as the wrap leg (N-1, 0) back to
    the first tank stop. Summing the rows telescopes to

        \varphi m_{N-1,f} = \sum_{p} b_{p,f} - \sum_{c} \sum_{p} y_{c,f,p}
        - \sum_{c} \sum_{p=1}^{N-1} x_{c,f,(p-1,p)}

    and the bunkered_equals_spent row, which spends over every leg including the
    wrap leg, reduces this to \varphi m_{N-1,f} = \sum_{c} x_{c,f,(N-1,0)}: the tank
    leaves the last tank stop holding exactly the wrap leg's fuel and reaches the
    first tank stop empty.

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
    previous = {e: i for i, e in route.get_tank_legs()}

    rows = block.mass_conservation
    mass_tank = block.mass_tank
    bunker = block.bunker
    spend_sea = block.spend_sea
    spend_port = block.spend_port
    model = alg.model

    for f, converters in vessel.converters_per_fuel.items():
        port_converters = vessel.port_converters_per_fuel[f]

        for p in tank_stops:
            key = (v, p, f)
            constraint = add_constraint(
                alg, block, rows, key, "==", "mass_conservation", route
            )

            model.set_coefficient(constraint, mass_tank[v, p, f], voyages)

            if key in bunker:
                model.set_coefficient(constraint, bunker[key], -1.0)

            for c in port_converters:
                model.set_coefficient(constraint, spend_port[v, c, f, p], 1.0)

            # no tank leg reaches the first tank stop, whose tank starts empty
            if p in previous:
                i = previous[p]
                model.set_coefficient(constraint, mass_tank[v, i, f], -voyages)

                for c in converters:
                    model.set_coefficient(constraint, spend_sea[v, c, f, i, p], 1.0)
