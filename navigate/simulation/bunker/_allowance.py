# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
Read the allowance a cargo-mile earns a vessel under a regulation.

Policy stores what a cargo-mile earns and the fleet the cargo-miles; the bunker reads
both, to hold a vessel type to the allowance of its moved work and to price that
allowance (ARCHITECTURE.md, Data-flow invariants).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    from navigate.core.nodes.regulation import Regulation
    from navigate.core.nodes.vessel import Vessel
    from navigate.util.types_ import FloatArray


def get_allowance_per_cargo_mile(
    vessel: Vessel, regulation: Regulation, idx: int
) -> tuple[FloatArray, FloatArray]:
    """
    Return the allowance a cargo-mile on each of a vessel's legs earns it.

    Parameters
    ----------
    vessel
        Vessel policed.
    regulation
        Regulation giving the allowance.
    idx
        Time-step index the allowance is read at.

    Returns
    -------
    tuple[FloatArray, FloatArray]
        Allowance an actual cargo-mile on each leg earns, in the order of
        ``Route.get_legs``, in tCO2e/cargo-mile; then that of a nominal cargo-mile.
    """
    v = vessel.name
    expectation = regulation.expectation
    per_actual = expectation.allowance_per_cargo_mile
    per_nominal = expectation.allowance_per_cargo_mile_nominal

    keys = [(v, leg) for leg in vessel.route.get_leg_keys()]
    actual = np.array([per_actual[key][idx] for key in keys])
    nominal = np.array([per_nominal[key][idx] for key in keys])

    return actual, nominal
