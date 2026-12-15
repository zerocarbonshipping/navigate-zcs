# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
Shared helpers for test suites that run full simulations in-process.

Used by tests/end_to_end, so every deck runs through the same runner and
universal invariants.
"""

from __future__ import annotations

import math
import os
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np

from navigate.app.cli import ASSUMPTIONS_ENV_VAR
from navigate.driver import run_deck
from navigate.util import dates_to_years

if TYPE_CHECKING:
    from navigate.output import SimulationResults

REPO_ROOT = Path(__file__).resolve().parents[2]


def default_assumptions_dir() -> Path:
    """
    Resolve the assumptions directory the way the CLI does.

    Checks the environment variable first, falling back to the repository checkout
    containing this test tree.

    Returns
    -------
    Path to the assumptions directory.
    """
    env = os.environ.get(ASSUMPTIONS_ENV_VAR)
    if env:
        return Path(env)
    return REPO_ROOT / "assumptions"


def run_simulation(sim_dir: Path, data_dir: Path | None = None) -> SimulationResults:
    """
    Run the deck '<sim_dir>/<sim_dir.name>.nav'.

    Parameters
    ----------
    sim_dir
        Deck directory; must contain a .nav file named after the directory.
    data_dir
        Assumptions directory; resolved via default_assumptions_dir if None.

    Returns
    -------
    The results of the completed run, exposing results and nodes.
    """
    nav_file = sim_dir / f"{sim_dir.name}.nav"
    assert nav_file.exists(), f"Missing {nav_file}"

    return run_deck(nav_file, data_dir=data_dir or default_assumptions_dir())


def check_invariants(results: SimulationResults) -> None:
    """
    Verify universal invariants that must hold for every completed simulation.

    Parameters
    ----------
    results
        Results of a completed run.
    """
    timeline = dates_to_years(results.reported_dates, results.reported_dates[0])
    assert len(timeline) >= 2
    assert np.all(np.diff(timeline) > 0), "Timeline is not strictly increasing"
    assert not np.any(np.isnan(timeline))
    assert not np.any(np.isinf(timeline))

    fleets = results.nodes.fleets
    assert len(fleets) > 0, "No fleets defined"
    total_vessels = sum(len(f.vessels) for f in fleets.values())
    assert total_vessels > 0, "No vessels in any fleet"

    for fuel_name, energy in results.global_results.consumed_energy.items():
        assert not np.any(np.isnan(energy)), f"NaN consumed energy for '{fuel_name}'"
        assert not np.any(np.isinf(energy)), (
            f"Infinite consumed energy for '{fuel_name}'"
        )
        assert np.all(energy >= -1e-9), f"Negative consumed energy for '{fuel_name}'"

    for producer_name, producer in results.nodes.producers.items():
        development = producer.results.development
        assert not np.any(np.isnan(development)), (
            f"NaN development for '{producer_name}'"
        )
        assert np.all(development >= -1e-9), (
            f"Negative development for '{producer_name}'"
        )

        # the plants a producer with an EPC sector commits at a step take no more
        # of its capacity over the step than the capacity delivers then
        if math.isinf(producer.epc_capacity):
            continue

        utilization = producer.results.epc_utilization
        written = ~np.isnan(utilization)
        assert np.all(utilization[written] <= 1.0 + 1e-6), (
            f"Committed orders exceed the EPC capacity of '{producer_name}'"
        )
        assert np.all(producer.results.epc_capacity >= -1e-9), (
            f"Negative EPC capacity for '{producer_name}'"
        )
