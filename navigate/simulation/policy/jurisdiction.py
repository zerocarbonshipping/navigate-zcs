# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Attribution of ports and legs to a regulation's jurisdiction."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from navigate.core.nodes.regulation import Regulation
    from navigate.core.nodes.route import Route
    from navigate.util.types_ import FloatArray


def calculate_jurisdiction_fractions(
    regulation: Regulation, routes: dict[str, Route], times: FloatArray, idx: int
) -> None:
    """
    Calculate the regulated fraction of every route port and leg.

    A port inside the jurisdiction is regulated at the intra fraction and one outside
    not at all; a leg at the intra, inter or extra fraction as both, one or neither of
    its ports lie inside. The fractions are Forecasts that events can change, so they
    are rewritten over the remaining timeline every step.

    Parameters
    ----------
    regulation
        Regulation whose jurisdiction the ports and legs are attributed to.
    routes
        All routes in the simulation.
    times
        Remaining timeline, in years.
    idx
        Current time-step index.
    """
    expectation = regulation.expectation
    jurisdiction = {port.name for port in regulation.jurisdiction}

    intra = regulation.intra_fraction.get(times)
    inter = regulation.inter_fraction.get(times)
    extra = regulation.extra_fraction.get(times)

    for route in routes.values():
        for port in route.ports:
            fraction = intra if port.name in jurisdiction else 0.0
            expectation.port_fraction[port.name][idx:] = fraction

        for leg in route.get_leg_keys():
            inside = [name in jurisdiction for name in leg]

            if all(inside):
                fraction = intra
            elif any(inside):
                fraction = inter
            else:
                fraction = extra

            expectation.leg_fraction[leg][idx:] = fraction
