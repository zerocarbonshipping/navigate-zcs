# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""
Yearly cost, WTT and operating flows of assets, and the Component that holds them.

Component is used by the fleet's charter and technology costs and by fuel production.
"""

from __future__ import annotations

import math
from functools import partial
from typing import TYPE_CHECKING

import numpy as np

from navigate.util import DAYS_PER_YEAR, snap_to_whole, subtract

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable

    from navigate.core.nodes.converter import Converter
    from navigate.core.nodes.region import Region
    from navigate.core.nodes.tank import Tank
    from navigate.core.nodes.technology import Technology
    from navigate.util.types_ import FloatArray, IntArray


class Component:
    """
    Cost and WTT flows of an asset on a calendar-year grid, with their time context.

    Every flow spans the horizon `lead_time + lifetime` in calendar-year bins
    anchored at `time_initial`. Operation commences at `time_commence`, after the
    lead time, and ends at `time_end`, after the lifetime; a bin holding either is
    prorated. `replacement_cycle` is None while the component lives as long as the
    asset; it is attached by `attach_process_cycle` or `attach_machinery_cycle`.

    Parameters
    ----------
    lead_time
        Lead time of the asset, in years.
    lifetime
        Lifetime of the asset, in years.
    time_initial
        Time of the investment decision, in years.
    emissions
        Names of the emissions to allocate a WTT flow for.
    """

    def __init__(
        self,
        lead_time: float,
        lifetime: float,
        time_initial: float,
        emissions: Iterable[str] = (),
    ) -> None:
        self.lead_time: float = lead_time
        self.lifetime: float = lifetime
        self.size: int = _get_flow_size(lead_time, lifetime)

        # flows
        self.capex_flow: FloatArray = np.zeros(self.size)
        self.opex_flow: FloatArray = np.zeros(self.size)
        self.tied_capital_flow: FloatArray = np.zeros(self.size)
        self.wtt_flows: dict[str, FloatArray] = {}
        for emission in emissions:
            self.wtt_flows[emission] = np.zeros(self.size)

        # the CAPEX locked at the investment decision, of this component and those
        # added to it, replacements left out
        self.initial_capex: float = 0.0

        # time context shared across methods, set by _update_time_context
        self.time_initial: float
        self.time_commence: float
        self.time_end: float
        self.year_starts: FloatArray
        self.operating_flow: FloatArray
        self._update_time_context(time_initial)

        self.replacement_cycle: _ReplacementCycle | None = None

    def attach_process_cycle(self, region: Region, process_name: str) -> None:
        """Attach the replacement cycle of a region process that has a lifetime."""
        lifetime = region.process_lifetimes[process_name]
        if lifetime is None:
            return

        # an event may reassign the replacement share, so it is read at call time
        def replacement(time: float) -> float:
            return region.process_replacements[process_name].get(time)

        self.replacement_cycle = _ReplacementCycle(lifetime.get, replacement, self)

    def attach_machinery_cycle(self, machinery: Converter | Tank | Technology) -> None:
        """Attach the replacement cycle of a machinery item that has a lifetime."""
        lifetime = machinery.lifetime
        if lifetime is None:
            return

        # an event may reassign the replacement share, so it is read at call time
        def replacement(time: float) -> float:
            return machinery.replacement.get(time)

        self.replacement_cycle = _ReplacementCycle(lifetime.get, replacement, self)

    def add_component(self, component: Component) -> None:
        """Add every flow of another component of the same horizon to this one."""
        self.capex_flow += component.capex_flow
        self.opex_flow += component.opex_flow
        self.tied_capital_flow += component.tied_capital_flow
        self.initial_capex += component.initial_capex

        for key, value in component.wtt_flows.items():
            self.wtt_flows[key] += value

    def reset(self, time_initial: float) -> None:
        """
        Zero all flow arrays and move the component to a new investment time.

        The array dimensions are preserved, and the replacement cycle, if any, is
        walked again over the new time context, so the component is in the same
        state as a freshly constructed one with the same lead time, lifetime and
        cycle callables.
        """
        self.capex_flow.fill(0)
        self.opex_flow.fill(0)
        self.tied_capital_flow.fill(0)
        for wtt in self.wtt_flows.values():
            wtt.fill(0)

        self.initial_capex = 0.0

        self._update_time_context(time_initial)

        cycle = self.replacement_cycle
        if cycle is not None:
            self.replacement_cycle = _ReplacementCycle(
                cycle.lifetime, cycle.replacement, self
            )

    def get_commence_index(self) -> int:
        """Return the calendar-year bin in which operation commences."""
        return _bin_index(self.time_commence, self.time_initial, self.size)

    def get_year_bins(self, times: FloatArray) -> IntArray:
        """
        Return the calendar-year bin of the year starting at each of the times.

        A time less than a day before a bin's start starts that bin's year, as whole
        years from a date can end most of a day off its anniversary. The bins are
        clamped to the horizon.
        """
        years = np.floor(times - self.time_initial + 1.0 / DAYS_PER_YEAR)
        bins: IntArray = np.clip(years.astype(int), 0, self.size - 1)
        return bins

    def get_cost_flow(self) -> FloatArray:
        """Return the total cost flow, OPEX plus CAPEX."""
        return self.opex_flow + self.capex_flow

    def _update_time_context(self, time_initial: float) -> None:
        """Recompute the time context from an investment time."""
        window = _operating_window(self.lead_time, self.lifetime, time_initial)
        flows = build_operating_flows(self.lead_time, self.lifetime, time_initial)

        self.time_initial = time_initial
        self.time_commence, self.time_end = window
        self.year_starts, self.operating_flow = flows


class _ReplacementCycle:
    """
    Lifetime and replacement lookups of a component shorter-lived than its asset.

    The replacement times and staircase segments are walked once, over the time
    context the component holds at construction.

    Parameters
    ----------
    lifetime
        Callable returning the component lifetime locked at a time, both in years.
    replacement
        Callable returning the replaceable share of the CAPEX locked at a time,
        in years.
    component
        Component whose time context the schedules are walked over.
    """

    def __init__(
        self,
        lifetime: Callable[[float], float],
        replacement: Callable[[float], float],
        component: Component,
    ) -> None:
        replacement_times = _calculate_replacement_times(component, lifetime)
        staircase_segments = _calculate_staircase_segments(component, replacement_times)

        self.lifetime: Callable[[float], float] = lifetime
        self.replacement: Callable[[float], float] = replacement
        self.replacement_times: list[float] = replacement_times
        self.staircase_segments: list[tuple[float, FloatArray]] = staircase_segments


def add_capex(component: Component, capex: Callable[[float], float]) -> None:
    """
    Add initial CAPEX spread over construction and recurring CAPEX at lifetime end.

    Parameters
    ----------
    component
        Component for which CAPEX costs are added.
    capex
        Callable returning the CAPEX locked at a time, in years: the initial CAPEX at
        the investment decision and the recurring CAPEX at each replacement.
    """
    _add_initial_capex_flow(component, capex)
    _add_recurring_capex_flow(component, capex)


def add_fixed_opex(component: Component, opex: Callable[[float], float]) -> None:
    """
    Add a fixed OPEX, locked at installation and each replacement.

    Parameters
    ----------
    component
        Component for which OPEX costs are added.
    opex
        Callable returning the yearly OPEX locked at an anchor time, in years.
    """
    component.opex_flow += _build_staircase_flow(component, opex)


def add_variable_opex(
    component: Component,
    metric: Callable[[float], float],
    price: Callable[[FloatArray], FloatArray],
) -> None:
    """
    Add a variable OPEX, the locked metric times its prevailing price.

    Parameters
    ----------
    component
        Component for which OPEX costs are added.
    metric
        Callable returning the metric (e.g. in tons/year) locked at an anchor time,
        in years.
    price
        Callable returning the price per unit of metric at absolute times, in years.
        Vectorized over arrays of times.
    """
    metric_flow = _build_staircase_flow(component, metric)
    component.opex_flow += metric_flow * price(component.year_starts)


def add_fixed_wtt(component: Component, wtt: Callable[[str, float], float]) -> None:
    """
    Add the fixed WTT of every emission, locked at installation and each replacement.

    Parameters
    ----------
    component
        Component for which WTT emissions are added.
    wtt
        Callable returning the yearly WTT of an emission locked at an anchor time, in
        years.
    """
    for emission in component.wtt_flows:
        emission_wtt = partial(wtt, emission)
        component.wtt_flows[emission] += _build_staircase_flow(component, emission_wtt)


def add_variable_wtt(
    component: Component,
    metric: Callable[[float], float],
    factor: Callable[[str, FloatArray], FloatArray],
) -> None:
    """
    Add the variable WTT of every emission, the locked metric times its factor.

    The staircase flow of the metric is shared across emissions, so it is built once.

    Parameters
    ----------
    component
        Component for which WTT emissions are added.
    metric
        Callable returning the metric locked at an anchor time, in years.
    factor
        Callable returning the WTT factor of an emission per unit of metric at
        absolute times, in years. Vectorized over arrays of times.
    """
    if not component.wtt_flows:
        return

    metric_flow = _build_staircase_flow(component, metric)
    year_starts = component.year_starts

    for emission in component.wtt_flows:
        emission_factor = factor(emission, year_starts)
        component.wtt_flows[emission] += metric_flow * emission_factor


def build_production_flow(component: Component, production: float) -> FloatArray:
    """
    Expand a fixed annual production into a calendar-year flow.

    The flow is zero during the construction lead time, and the first and last
    operational years are prorated by their overlap with the operating window.

    Parameters
    ----------
    component
        Component for which the production flow is built.
    production
        Constant production rate, in tons/year.

    Returns
    -------
    FloatArray
        Production per calendar year over the horizon `lead_time + lifetime`, in tons.
    """
    return production * component.operating_flow


def build_cargo_flow(
    component: Component, cargo: FloatArray, timeline: FloatArray
) -> FloatArray:
    """
    Expand variable annual cargo-miles into a calendar-year flow.

    The flow is zero during the construction lead time, and the first and last
    operational years are prorated by their overlap with the operating window.

    Parameters
    ----------
    component
        Component for which the cargo-mile flow is built.
    cargo
        Variable cargo-mile rate, in cargo-miles/year.
    timeline
        Timeline at which `cargo` is defined, in years.

    Returns
    -------
    FloatArray
        Cargo-miles per calendar year over the horizon `lead_time + lifetime`.
    """
    rate = np.interp(component.year_starts, timeline, cargo)
    return rate * component.operating_flow


def build_operating_flows(
    lead_time: float, lifetime: float, time_initial: float
) -> tuple[FloatArray, FloatArray]:
    """
    Build the calendar-year grid of an asset and the fraction of each year it operates.

    The operating flow is zero during the lead time and one during operational years,
    with the first and last operational years prorated by their overlap with the
    operating window. Both span `lead_time + lifetime` years, so cost, production and
    age flows built on them share one basis and spread cost only over the years the
    asset operates.

    Parameters
    ----------
    lead_time
        Lead time of the asset, in years.
    lifetime
        Lifetime of the asset, in years.
    time_initial
        Time of the investment decision, in years.

    Returns
    -------
    tuple[FloatArray, FloatArray]
        Start time of each year, in years, and the fraction of each year the asset
        operates.
    """
    size = _get_flow_size(lead_time, lifetime)
    year_starts = time_initial + np.arange(size, dtype=float)

    time_commence, time_end = _operating_window(lead_time, lifetime, time_initial)
    operating_flow = _overlap_years(year_starts, time_commence, time_end)

    return year_starts, operating_flow


def _get_flow_size(lead_time: float, lifetime: float) -> int:
    """
    Get the number of yearly bins needed to hold an asset's construction and operation.

    The number of years is the ceiling of the lead time plus the lifetime, to account
    for durations with decimals.

    Parameters
    ----------
    lead_time
        Lead time of the asset, in years.
    lifetime
        Lifetime of the asset, in years.

    Returns
    -------
    int
        Number of yearly bins.
    """
    return math.ceil(_horizon(lead_time, lifetime))


def get_cost_stop(
    timeline: FloatArray, idx: int, lead_time: float, lifetime: float
) -> int:
    """
    Get the index one past the last time-step an asset's cost reads over its horizon.

    The horizon runs `lead_time + lifetime` years from the investment decision at
    time-step `idx`. The cost reads every time-step that starts inside it, and those
    its yearly samples interpolate from, whatever the length of the time-steps.

    Parameters
    ----------
    timeline
        Simulation timeline, in years.
    idx
        Time-step of the investment decision.
    lead_time
        Lead time of the asset, in years.
    lifetime
        Lifetime of the asset, in years.

    Returns
    -------
    int
        Index one past the last time-step the cost reads, at least `idx + 1` and at
        most the number of time-steps.
    """
    time_initial = timeline[idx]
    last_year = _get_flow_size(lead_time, lifetime) - 1

    _, time_end = _operating_window(lead_time, lifetime, time_initial)
    last_year_start = time_initial + last_year

    horizon_stop = _count_steps_before(timeline, time_end)
    support_index = _count_steps_before(timeline, last_year_start)
    stop = max(horizon_stop, support_index + 1)

    return min(stop, timeline.size)


def trim_flow_to_window(flow: FloatArray, span: float, window: float) -> FloatArray:
    """
    Trim a yearly flow over `span` years to the amount over its first `window` years.

    Each year of the flow holds the amount over the part of it the span covers, so a
    year the window cuts keeps the window's share of that part.

    Parameters
    ----------
    flow
        Yearly flow over `span` years, a partial final year holding its prorated amount.
    span
        Years the flow covers.
    window
        Years to keep, at most `span`.

    Returns
    -------
    FloatArray
        Trimmed copy; the input flow is left untouched.
    """
    kept = expand_to_flow(window, 1.0)
    spanned = expand_to_flow(span, 1.0)

    return flow[: kept.size] * kept / spanned[: kept.size]


def expand_to_flow(lifetime: float, value: float) -> FloatArray:
    """
    Expand a yearly property of an asset to a flow over the lifetime of the asset.

    Parameters
    ----------
    lifetime
        Lifetime of the asset, in years.
    value
        Yearly value of operations.

    Returns
    -------
    FloatArray
        A vector filled with `value`, the partial final year prorated.
    """
    flows = build_operating_flows(lead_time=0.0, lifetime=lifetime, time_initial=0.0)
    _, operating_flow = flows

    return value * operating_flow


def _bin_index(time: float, time_initial: float, size: int) -> int:
    """
    Map an absolute time to its calendar-year bin index, clamped to the horizon.

    Parameters
    ----------
    time
        Absolute time, in years.
    time_initial
        Time of the investment decision, in years.
    size
        Number of calendar-year bins.

    Returns
    -------
    int
        Zero-based bin index clamped to [0, size - 1].
    """
    # a time a rounding remainder short of a bin's start lies in that bin
    scale = max(abs(time), abs(time_initial))
    bin_idx = math.floor(snap_to_whole(time - time_initial, scale))
    return min(max(bin_idx, 0), size - 1)


def _count_steps_before(timeline: FloatArray, time: float) -> int:
    """Count the time-steps starting before a time, one within a day of it on it."""
    # whole years from a date other than 1 January end up to half a day off its
    # anniversary, as the calendar years between them differ in length
    is_before = subtract(timeline, time, tolerance=1.0 / 365.0) < 0.0
    return int(np.count_nonzero(is_before))


def _horizon(lead_time: float, lifetime: float) -> float:
    """
    Sum an asset's lead time and lifetime into the years it spans.

    A sum a residual away from a whole number of years is snapped to it, so a whole
    number summed from fractional parts, as 0.1 + 2.9, ends exactly on a bin edge.

    Parameters
    ----------
    lead_time
        Lead time of the asset, in years.
    lifetime
        Lifetime of the asset, in years.

    Returns
    -------
    float
        Years from the investment decision to the end of operation.
    """
    horizon = lead_time + lifetime
    return snap_to_whole(horizon, horizon)


def _operating_window(
    lead_time: float, lifetime: float, time_initial: float
) -> tuple[float, float]:
    """
    Calculate the times an asset commences and ends operation.

    Parameters
    ----------
    lead_time
        Lead time of the asset, in years.
    lifetime
        Lifetime of the asset, in years.
    time_initial
        Time of the investment decision, in years.

    Returns
    -------
    tuple[float, float]
        Times of commencement and of the end of operation, in years.
    """
    time_commence = time_initial + lead_time
    time_end = time_initial + _horizon(lead_time, lifetime)

    return time_commence, time_end


def _overlap_years(year_starts: FloatArray, start: float, end: float) -> FloatArray:
    """
    Calculate the fraction of each calendar year the interval [start, end) covers.

    Parameters
    ----------
    year_starts
        Start time of each year, in years.
    start
        Start of the interval, in years.
    end
        End of the interval, exclusive, in years.

    Returns
    -------
    FloatArray
        Fraction of each year within the interval.
    """
    left = np.maximum(year_starts, start)
    right = np.minimum(year_starts + 1.0, end)
    overlap: FloatArray = np.clip(right - left, 0.0, 1.0)
    return overlap


def _calculate_replacement_times(
    component: Component, lifetime: Callable[[float], float]
) -> list[float]:
    """
    Walk the replacement timeline and return each replacement time.

    The first tranche is installed at commencement with its lifetime locked at the
    investment decision; each replacement's lifetime is locked at the replacement.
    The initial installation is not a replacement and is excluded.

    Parameters
    ----------
    component
        Component whose time context to walk.
    lifetime
        Callable returning the component lifetime locked at a time, both in years.

    Returns
    -------
    list[float]
        Replacement times, in years.
    """
    time_end = component.time_end
    times = []

    # a replacement a rounding remainder before the end of operation falls on it
    time = component.time_commence + lifetime(component.time_initial)
    while subtract(time, time_end) < 0.0:
        times.append(time)
        time += lifetime(time)

    return times


def _calculate_staircase_segments(
    component: Component, replacement_times: list[float]
) -> list[tuple[float, FloatArray]]:
    """
    Calculate the anchor time and normalized overlap of each component lifetime.

    Each segment runs from an installation to the next replacement, or to the end of
    operation. Its anchor time is the time at which a locked value is evaluated, and
    its normalized overlap is the overlap per calendar-year bin as a fraction of a
    year.

    Parameters
    ----------
    component
        Component whose time context to walk.
    replacement_times
        Replacement times, in years.

    Returns
    -------
    list[tuple[float, FloatArray]]
        One (anchor time, normalized overlap) pair per segment.
    """
    year_starts = component.year_starts

    # the first tranche is installed at commencement but locked at the investment
    installs = [component.time_commence, *replacement_times]
    anchors = [component.time_initial, *replacement_times]
    ends = [*replacement_times, component.time_end]

    segments = []
    for anchor, start, end in zip(anchors, installs, ends, strict=True):
        if end <= start:
            continue

        overlap = _overlap_years(year_starts, start, end)
        segments.append((anchor, overlap))

    return segments


def _add_initial_capex_flow(
    component: Component, capex: Callable[[float], float]
) -> None:
    """
    Add the initial CAPEX, spread uniformly over the construction period.

    The full initial CAPEX is locked at the investment decision (`time_initial`) and
    deposited into each calendar-year bin in proportion to its overlap with the
    construction window; without one it falls in the first bin. The tied up capital
    of the deposits is added by `_add_initial_tied_capital_flow`.

    Parameters
    ----------
    component
        Component for which CAPEX costs are added.
    capex
        Callable returning the CAPEX locked at the time of investment, in years.
    """
    time_initial = component.time_initial
    time_commence = component.time_commence
    year_starts = component.year_starts

    capex_t = capex(time_initial)

    if component.lead_time > 0.0:
        construction = _overlap_years(year_starts, time_initial, time_commence)
        deposits = capex_t * construction / component.lead_time
    else:
        deposits = np.zeros(component.size)
        deposits[0] = capex_t

    component.capex_flow += deposits
    component.initial_capex += capex_t
    _add_initial_tied_capital_flow(component, deposits)


def _add_initial_tied_capital_flow(component: Component, deposits: FloatArray) -> None:
    """
    Add the tied up capital of the initial CAPEX deposits.

    Tied up capital is built from two parts:
      1) Construction-in-Progress (CIP): cumulative initial CAPEX during construction
         bins before commencement.
      2) Straight-line depreciation from commencement (bin-start convention) with no
         residual value, applied as two tranches over the years each serves:
            - non-replaceable share: (1 - replace(time_initial)) depreciated from the
              commencement bin to the end of operation
            - replaceable share: replace(time_initial) depreciated over the component
              lifetime locked at time_initial, cut at the end of operation

    Parameters
    ----------
    component
        Component for which tied up capital is added.
    deposits
        Initial CAPEX deposits per calendar-year bin.
    """
    commence_idx = component.get_commence_index()
    component.tied_capital_flow[:commence_idx] += np.cumsum(deposits[:commence_idx])

    cycle = component.replacement_cycle
    if cycle is None:
        replaceable = 0.0
        lifetime_component = 0.0
    else:
        replaceable = cycle.replacement(component.time_initial)
        lifetime_component = cycle.lifetime(component.time_initial)

    basis = deposits.sum()
    lifetime_asset = component.time_end - component.year_starts[commence_idx]

    tranches = [
        (basis * (1.0 - replaceable), lifetime_asset),
        (basis * replaceable, min(lifetime_component, lifetime_asset)),
    ]
    for tranche, lifetime in tranches:
        _add_straight_line_depreciation(component, commence_idx, tranche, lifetime)


def _add_straight_line_depreciation(
    component: Component, start_idx: int, basis: float, lifetime: float
) -> None:
    """
    Add straight-line depreciated tied up capital to the component's flow.

    Tied up capital is evaluated at the start of each calendar-year bin (bin-start
    convention). No residual value is assumed; the tied up capital declines linearly
    from `basis` at `year_starts[start_idx]` to zero after `lifetime` years.

    Parameters
    ----------
    component
        Component for which tied up capital is added.
    start_idx
        Index of the first bin where depreciation begins.
    basis
        Initial tied up capital to depreciate (e.g., CAPEX tranche).
    lifetime
        Depreciation horizon, in years. If non-positive, no changes are applied.
    """
    if basis <= 0.0 or lifetime <= 0.0:
        return

    year_starts = component.year_starts[start_idx:]
    age = year_starts - year_starts[0]
    remaining = basis * (1.0 - age / lifetime)
    component.tied_capital_flow[start_idx:] += np.maximum(remaining, 0.0)


def _add_recurring_capex_flow(
    component: Component, capex: Callable[[float], float]
) -> None:
    """
    Add the recurring CAPEX of each replacement of a shorter-lived component.

    Each replacement's CAPEX is locked at its replacement time and deposited into the
    calendar-year bin holding it, scaled by the share of the component lifetime that
    fits before the end of operation. Its tied up capital depreciates straight-line
    from the bin start over the years it serves: the component lifetime locked at the
    replacement, cut at the end of operation.

    Parameters
    ----------
    component
        Component for which recurring CAPEX costs are added.
    capex
        Callable returning the recurring CAPEX at a replacement time, in years.
    """
    cycle = component.replacement_cycle
    if cycle is None:
        return

    for time_replace in cycle.replacement_times:
        lifetime = cycle.lifetime(time_replace)
        remaining = component.time_end - time_replace
        service = min(lifetime, remaining)
        share = service / lifetime
        capex_t = capex(time_replace) * cycle.replacement(time_replace) * share

        bin_idx = _bin_index(time_replace, component.time_initial, component.size)
        component.capex_flow[bin_idx] += capex_t

        _add_straight_line_depreciation(component, bin_idx, capex_t, service)


def _build_staircase_flow(
    component: Component, value: Callable[[float], float]
) -> FloatArray:
    """
    Build a piecewise-constant flow, locked at installation and each replacement.

    The first and last operational calendar years are prorated by the overlaps, which
    already reflect a fractional lead time and lifetime.

    Parameters
    ----------
    component
        Component for which the flow is built.
    value
        Callable returning the locked value at an anchor time, in years.

    Returns
    -------
    FloatArray
        Piecewise-constant flow per calendar year.
    """
    # a component as long-lived as its asset holds one value, zero during the lead
    # time and prorated in the years operation commences and ends
    cycle = component.replacement_cycle
    if cycle is None:
        return value(component.time_initial) * component.operating_flow

    flow = np.zeros(component.size)
    for anchor, overlap in cycle.staircase_segments:
        flow += value(anchor) * overlap

    return flow
