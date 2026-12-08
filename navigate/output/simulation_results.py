# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""The finished run, as the driver hands it to output."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from navigate.core.node_registry import GeneralNodes, Nodes
    from navigate.core.results import GlobalResults
    from navigate.util.types_ import DateArray


@dataclass(frozen=True, slots=True, eq=False)
class SimulationResults:
    """
    Hold everything a finished run hands to its results file.

    Parameters
    ----------
    reported_dates
        Dates the run reports, the dates of the deck to its end date.
    global_results
        Model-wide results.
    nodes
        Nodes of the deck, holding their results.
    general_nodes
        General nodes of the deck.
    """

    reported_dates: DateArray
    global_results: GlobalResults
    nodes: Nodes
    general_nodes: GeneralNodes
