# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
The Parser: reads a deck and its include files into nodes and a timeline of events.

navigate.driver's run_deck builds one to read the deck, then applies the events of each
date in `reported_dates`, the dates to the end date, with `read_events`. Reading is
four phases, each finished before the next starts: collect the files, and the library
files they reference, into declarations and events; resolve each event to the
declarations it targets; prune to the declarations the simulation holds; build the
nodes. The prune is the one phase the others do not depend on: without it, every
declaration is kept.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from navigate.exceptions import DeckError
from navigate.parser._build import Builder
from navigate.parser._collect import Collector
from navigate.parser._library import Library
from navigate.parser._prune import prune
from navigate.parser._resolve import check_pinned_calculators, resolve
from navigate.parser._syntax import bulleted

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

    from navigate.core.node_registry import GeneralNodes, Nodes
    from navigate.core.nodes.producer import Producer
    from navigate.parser._collect import StepDate
    from navigate.parser._resolve import BoundEvent
    from navigate.util.types_ import DateArray


class Parser:
    """Read and process Navigate input decks (.nav and .inc files)."""

    def __init__(self) -> None:
        self.nodes: Nodes
        self.general_nodes: GeneralNodes
        self.dates: DateArray
        self.reported_dates: DateArray

        self._builder: Builder
        self._events: dict[np.datetime64, list[BoundEvent]]

    def read_deck(
        self,
        path: Path,
        data_dir: Path | None = None,
        params: Mapping[str, str] | None = None,
    ) -> None:
        """
        Read and process the main .nav deck file.

        Parameters
        ----------
        path
            Full or relative path to the input deck file.
        data_dir
            Assumptions data folder.
        params
            Value of each %NAME% placeholder of the deck's files, as text.
        """
        collector = Collector(Library(data_dir), params)
        collector.read_deck(path.resolve())

        events = resolve(collector)
        pruning = prune(collector, events)
        check_pinned_calculators(collector, pruning.kept, pruning.events)

        self._builder = Builder(collector, pruning.kept)
        self.general_nodes = self._builder.build_general_nodes()
        model_definition = self.general_nodes.model_definition
        start_date = model_definition.start_date

        self.dates = _time_steps(collector.timeline, start_date)
        self.reported_dates = _reported_dates(self.dates, model_definition.end_date)
        self._events = _events_by_date(pruning.events, start_date)

        self.nodes = self._builder.build_nodes()
        _check_epc_calibrations(self.nodes.producers, model_definition.discount_rate)

    def read_events(self, date: np.datetime64) -> bool:
        """
        Apply the events queued at a date and refresh the dependent nodes.

        Parameters
        ----------
        date
            A date from ``dates``; a date with no queued events only refreshes
            the dependencies.

        Returns
        -------
        bool
            Whether the events applied at least one statement.
        """
        events = self._events.get(date, [])
        self._builder.apply_events(events)

        return any(block.body for block, _ in events)


def _time_steps(timeline: list[StepDate], start_date: np.datetime64) -> DateArray:
    """Build the dates of the timeline: the start date and every Date."""
    dated = {date for date in timeline if date is not None}

    before_start: list[str] = []
    for date in sorted(dated):
        if date < start_date:
            before_start.append(f"Date '{date}' is before start date '{start_date}'")

    if before_start:
        listed = bulleted(before_start)
        raise DeckError(
            f"Inconsistent timeline detected:{listed}\nAll defined dates must be "
            "later than the start date."
        )

    return np.array(sorted({start_date, *dated}), dtype="datetime64[D]")


def _reported_dates(dates: DateArray, end_date: np.datetime64 | None) -> DateArray:
    """Select the dates the simulation steps through and reports, to the end date."""
    if end_date is None:
        return dates

    if end_date not in dates:
        raise DeckError(
            f"EndDate '{end_date}' of the ModelDefinition is not a date of the "
            f"timeline.\nIt must be the start date '{dates[0]}' or a later Date of "
            "the EVENTS section."
        )

    return dates[dates <= end_date]


def _check_epc_calibrations(
    producers: dict[str, Producer], discount_rate: float
) -> None:
    """
    Raise where an EPC sector can grow but its capacity costs nothing to keep.

    A sector free to keep (``EpcSector.is_free_to_keep``) would grow without bound.
    The check needs the DiscountRate, which the producer's own checks do not see.
    """
    for producer in producers.values():
        sector = producer.epc_sector
        if sector is None or sector.maximum_growth == 0.0:
            continue

        if sector.is_free_to_keep(discount_rate):
            raise DeckError(
                f"{producer}: EpcMaximumGrowth ({sector.maximum_growth}) lets the EPC"
                " sector grow, which is rejected where the DiscountRate of the"
                " ModelDefinition, EpcDecay and the EpcIdleDecay of the band holding"
                " 1 - EpcNormalUtilization are all 0: its capacity would cost nothing"
                " to keep."
            )


def _events_by_date(
    events: list[BoundEvent], start_date: np.datetime64
) -> dict[np.datetime64, list[BoundEvent]]:
    """Key the events by date; on the start date the Start blocks come first."""
    queue: dict[np.datetime64, list[BoundEvent]] = {}

    # the Start blocks are queued first, so on the start date they apply before
    # the blocks dated on it; each pass keeps read order
    for block, targets in events:
        if block.date is None:
            queue.setdefault(start_date, []).append((block, targets))

    for block, targets in events:
        if block.date is not None:
            queue.setdefault(block.date, []).append((block, targets))

    return queue
