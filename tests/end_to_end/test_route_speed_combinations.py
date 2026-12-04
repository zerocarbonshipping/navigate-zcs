# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Every RouteType x AllowSpeedManagement of a fleet runs."""

from __future__ import annotations

import itertools

import numpy as np
import pytest

from navigate.core.enum_ import RouteTypeID

ROUTE_TYPES = ("LINER", "TRAMP")

FLEET = "container_15000_teu"
ROUTE = "combination_route"


def _run(run_combination, route_type, speed_management):
    return run_combination(
        (f"route_{route_type.lower()}.inc", {}),
        (
            "fleet_speed.inc",
            {"allow_speed_management": "TRUE" if speed_management else "FALSE"},
        ),
    )


def _vessels(results):
    return results.nodes.fleets[FLEET].vessels


@pytest.mark.parametrize(
    ("route_type", "speed_management"),
    list(itertools.product(ROUTE_TYPES, (True, False))),
)
def test_fleet_sails_its_route(run_combination, route_type, speed_management):
    vessels = _vessels(_run(run_combination, route_type, speed_management))

    for vessel in vessels:
        assert vessel.route.name == ROUTE
        assert vessel.route.route_type == RouteTypeID[route_type]

    if not speed_management:
        return

    for vessel in vessels:
        decided = vessel.results.actual_speed[1:]
        assert np.all(np.isfinite(decided)), f"{vessel} took no speed decision"
