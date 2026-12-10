# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Define the Plant node, a fuel production plant type a producer builds."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

from navigate.core import (
    SECTION_DEFINE,
    Scalar,
    as_list,
    as_scalar,
    assign_nondecreasing_list,
    assign_open_ended_list,
    assign_reference,
    assign_value,
    check_lengths_match,
    deck_attribute,
    deck_command,
    write_matching_keys,
)
from navigate.core.enum_ import NodeTypeID
from navigate.core.expectations import PlantExpectation
from navigate.core.node import Node
from navigate.core.results import PlantResults

if TYPE_CHECKING:
    from navigate.core.nodes.emission import Emission
    from navigate.core.nodes.feedstock import Feedstock
    from navigate.core.nodes.fuel import Fuel
    from navigate.core.nodes.port import Port
    from navigate.core.nodes.process import Process
    from navigate.core.nodes.region import Region
    from navigate.core.nodes.source import Source
    from navigate.core.nodes.transport import Transport
    from navigate.core.results import ResultsContext
    from navigate.core.types_ import ForecastArgument, ForecastInput


class Plant(Node):
    """A plant type: its fuel, process, region, source, capacity and transport."""

    type = NodeTypeID.PLANT

    def __init__(self, name: str) -> None:
        super().__init__(name)

        # external variables -----------------------------------------------------------
        self.fuel: Fuel
        self.process: Process
        self.region: Region
        self.source: Source

        self.capacity: ForecastInput
        self.uptime: ForecastInput = Scalar(1.0)
        self.lifetime: ForecastInput = Scalar(30.0)
        self.lead_time: ForecastInput = Scalar(1.0)

        self.cost_of_capital: ForecastInput = Scalar(0.0)

        self.site_capacity: list[float] = [math.inf]
        self.site_capex_factor: list[float] = [1.0]

        self.feed_transports: dict[str, Transport | None] = {}
        self.feed_distances: dict[str, ForecastInput | None] = {}

        self.fuel_transports: dict[str, Transport | None] = {}
        self.fuel_distances: dict[str, ForecastInput | None] = {}

        # internal variables -----------------------------------------------------------
        self.expectation: PlantExpectation
        self.results: PlantResults = PlantResults()

        self.has_site_tiers: bool

        self.feed_deliveries: dict[str, tuple[Transport, ForecastInput] | None] = {}
        self.fuel_deliveries: dict[str, tuple[Transport, ForecastInput] | None] = {}

    # external methods (DSL attributes) ------------------------------------------------
    @deck_attribute(SECTION_DEFINE, required=True)
    def set_fuel(self, value: Fuel) -> None:
        """Set the fuel produced by the plant."""
        self.fuel = assign_reference(value, NodeTypeID.FUEL)

    @deck_attribute(SECTION_DEFINE, required=True)
    def set_process(self, value: Process) -> None:
        """Set the production process used by the plant."""
        self.process = assign_reference(value, NodeTypeID.PROCESS)

    @deck_attribute(SECTION_DEFINE, required=True)
    def set_region(self, value: Region) -> None:
        """Set the region in which the plant is built."""
        self.region = assign_reference(value, NodeTypeID.REGION)

    @deck_attribute(SECTION_DEFINE, required=True)
    def set_source(self, value: Source) -> None:
        """Set the energy source powering the plant."""
        self.source = assign_reference(value, NodeTypeID.SOURCE)

    @deck_attribute(required=True)
    def set_capacity(self, value: ForecastArgument) -> None:
        """Set the production capacity of the plant."""
        self.capacity = assign_value(
            as_scalar(value),
            type_=(NodeTypeID.FORECAST, NodeTypeID.VARIABLE),
            lower=0.0,
            inclusive_lower=False,
        )

    @deck_attribute()
    def set_uptime(self, value: ForecastArgument) -> None:
        """Set the production uptime of the plant."""
        self.uptime = assign_value(
            as_scalar(value),
            type_=(NodeTypeID.FORECAST, NodeTypeID.VARIABLE),
            lower=0.0,
            upper=1.0,
            inclusive_lower=False,
        )

    @deck_attribute()
    def set_lifetime(self, value: ForecastArgument) -> None:
        """Set the lifetime of the plant."""
        self.lifetime = assign_value(
            as_scalar(value),
            type_=(NodeTypeID.FORECAST, NodeTypeID.VARIABLE),
            lower=0.0,
            inclusive_lower=False,
        )

    @deck_attribute()
    def set_lead_time(self, value: ForecastArgument) -> None:
        """Set the planning-to-production lead time of the plant."""
        self.lead_time = assign_value(
            as_scalar(value),
            type_=(NodeTypeID.FORECAST, NodeTypeID.VARIABLE),
            lower=0.0,
        )

    @deck_attribute()
    def set_cost_of_capital(self, value: ForecastArgument) -> None:
        """Set the cost of capital of the plant."""
        self.cost_of_capital = assign_value(
            as_scalar(value),
            type_=(NodeTypeID.FORECAST, NodeTypeID.VARIABLE),
            lower=0.0,
        )

    @deck_attribute(SECTION_DEFINE)
    def set_site_capacity(self, value: float | list[float]) -> None:
        """Set the capacity of each site tier of the plant."""
        entries: list[float] = as_list(value)
        self.site_capacity = assign_open_ended_list(
            entries, lower=0.0, inclusive_lower=False
        )

    @deck_attribute(SECTION_DEFINE)
    def set_site_capex_factor(self, value: float | list[float]) -> None:
        """Set the factor on the capital cost of each site tier of the plant."""
        entries: list[float] = as_list(value)
        self.site_capex_factor = assign_nondecreasing_list(entries, lower=1.0)

    # external methods (DSL commands) --------------------------------------------------
    @deck_command()
    def set_feed_transport(self, key: str, value: Transport) -> None:
        """Set the transport mode delivering a feedstock or process output."""
        write_matching_keys(
            key, assign_reference(value, NodeTypeID.TRANSPORT), self.feed_transports
        )

    @deck_command()
    def set_feed_distance(self, key: str, value: ForecastArgument) -> None:
        """Set the distance a feedstock or process output is transported."""
        write_matching_keys(
            key,
            assign_value(
                as_scalar(value),
                type_=(NodeTypeID.FORECAST, NodeTypeID.VARIABLE),
                lower=0.0,
            ),
            self.feed_distances,
        )

    @deck_command()
    def set_fuel_transport(self, key: str, value: Transport) -> None:
        """Set the transport mode delivering the produced fuel to a port."""
        write_matching_keys(
            key, assign_reference(value, NodeTypeID.TRANSPORT), self.fuel_transports
        )

    @deck_command()
    def set_fuel_distance(self, key: str, value: ForecastArgument) -> None:
        """Set the distance the produced fuel is transported to a port."""
        write_matching_keys(
            key,
            assign_value(
                as_scalar(value),
                type_=(NodeTypeID.FORECAST, NodeTypeID.VARIABLE),
                lower=0.0,
            ),
            self.fuel_distances,
        )

    # internal methods -----------------------------------------------------------------
    def apply_defaults(self) -> None:
        # the site tiers are DEFINE-only, so whether they differ from the default, one
        # tier without limit at the plant's own capital cost, is fixed from here on
        limited = self.site_capacity != [math.inf]
        priced = self.site_capex_factor != [1.0]
        self.has_site_tiers = limited or priced

    def apply_command_defaults(self) -> None:
        self.feed_deliveries = self._deliveries(
            self.feed_transports, self.feed_distances
        )
        self.fuel_deliveries = self._deliveries(
            self.fuel_transports, self.fuel_distances
        )

    def check_consistency(self) -> None:
        if self.fuel.liquid_market:
            raise ValueError(
                f"{self}: Unable to assign {self.fuel} to attribute 'Fuel' as it"
                " belongs to a liquid market ('LiquidMarket = TRUE')."
            )

        self._check_distances_have_transport(self.feed_transports, self.feed_distances)
        self._check_distances_have_transport(self.fuel_transports, self.fuel_distances)

        check_lengths_match(
            self,
            "SiteCapacity",
            self.site_capacity,
            "SiteCapexFactor",
            self.site_capex_factor,
        )

    def initialize_dependencies(
        self,
        feedstocks: dict[str, Feedstock],
        ports: dict[str, Port],
        processes: dict[str, Process],
    ) -> None:
        """
        Initialize dependent dictionaries to allow wildcarding in command calls.

        Parameters
        ----------
        feedstocks
            All feedstocks in the simulation.
        ports
            All ports in the simulation.
        processes
            All processes in the simulation.
        """
        for feed_name in [*feedstocks, *processes]:
            self.feed_transports.setdefault(feed_name, None)
            self.feed_distances.setdefault(feed_name, None)

        for port_name in ports:
            self.fuel_transports.setdefault(port_name, None)
            self.fuel_distances.setdefault(port_name, None)

    def initialize_expectation(
        self,
        length: int,
        emissions: dict[str, Emission],
        feedstocks: dict[str, Feedstock],
        ports: dict[str, Port],
        processes: dict[str, Process],
    ) -> None:
        self.expectation = PlantExpectation(
            length, emissions, feedstocks, ports, processes, self.site_capacity
        )

    def initialize_results(self, context: ResultsContext) -> None:
        self.results.initialize(context)

    @staticmethod
    def _deliveries(
        transports: dict[str, Transport | None],
        distances: dict[str, ForecastInput | None],
    ) -> dict[str, tuple[Transport, ForecastInput] | None]:
        """
        Pair each transport with its distance, zero where none is assigned.

        A name without a transport maps to None.
        """
        deliveries: dict[str, tuple[Transport, ForecastInput] | None] = {}
        for name, transport in transports.items():
            distance = distances[name]
            if transport is None:
                deliveries[name] = None
            elif distance is None:
                deliveries[name] = (transport, Scalar(0.0))
            else:
                deliveries[name] = (transport, distance)

        return deliveries

    def _check_distances_have_transport(
        self,
        transports: dict[str, Transport | None],
        distances: dict[str, ForecastInput | None],
    ) -> None:
        """Raise where a distance is assigned but no transport carries it."""
        for name, transport in transports.items():
            if transport is None and distances[name] is not None:
                raise ValueError(
                    f"{self}: Unable to assign a transport distance to '{name}' as no"
                    " transport is assigned."
                )
