# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

"""Define the Producer node, which builds and runs the plants of a fuel pathway."""

from __future__ import annotations

import logging
import math
from typing import TYPE_CHECKING

from navigate.core import (
    SECTION_DEFINE,
    Scalar,
    as_list,
    as_scalar,
    assign_boolean,
    assign_fraction_list,
    assign_integer,
    assign_list,
    assign_nondecreasing_list,
    assign_reference_list,
    assign_value,
    check_forecast_is_cumulative,
    check_lengths_match,
    check_tables_are_finite,
    check_tables_are_nonnegative,
    deck_attribute,
    deck_command,
    write_matching_keys,
)
from navigate.core.enum_ import NodeTypeID
from navigate.core.epc_sector import EpcSector, build_epc_sector, has_epc_sector
from navigate.core.expectations import ProducerExpectation
from navigate.core.node import Node
from navigate.core.results import ProducerResults
from navigate.exceptions import UnassignedAttributeError
from navigate.util import drop_negligible, is_negligible

if TYPE_CHECKING:
    from collections.abc import Sequence

    from navigate.core.increment import PlantIncrement
    from navigate.core.nodes.feedstock import Feedstock
    from navigate.core.nodes.forecast import Forecast
    from navigate.core.nodes.fuel import Fuel
    from navigate.core.nodes.plant import Plant
    from navigate.core.nodes.port import Port
    from navigate.core.nodes.process import Process
    from navigate.core.results import ResultsContext
    from navigate.core.types_ import (
        CurveTableArgument,
        CurveTableInput,
        ForecastArgument,
        ForecastInput,
        ScalarArgument,
        ScalarInput,
    )

logger = logging.getLogger(__name__)


class Producer(Node):
    """A fuel producer: its buildable plants, pipeline, constraints and exports."""

    type = NodeTypeID.PRODUCER

    def __init__(self, name: str) -> None:
        super().__init__(name)

        # external variables -----------------------------------------------------------
        self.plants: list[Plant]

        # initial conditions
        self.initial_capacity: list[ScalarInput] = []
        self.initial_age_distribution: list[CurveTableInput] = []

        # the EPC sector: its capacity, and the inputs a finite, positive capacity
        # requires
        self.epc_capacity: float = math.inf
        self.epc_margin: float | None = None
        self.epc_normal_utilization: float | None = None
        self.epc_tiers: int | None = None
        self.epc_maximum_growth: float | None = None
        self.epc_decay: float | None = None
        self.epc_idle_share: list[float] | None = None
        self.epc_idle_decay: list[float] | None = None

        # per plant, keyed by its name
        self.existing_pipelines: dict[str, Forecast | None] = {}
        self.allow_plants: dict[str, bool] = {}

        # per feed, keyed by the name of the feedstock or process
        self.feed_limits: dict[str, ForecastInput | None] = {}

        # per port, keyed by its name
        self.export_weights: dict[str, ForecastInput] = {}

        # internal variables -----------------------------------------------------------
        self.expectation: ProducerExpectation
        self.results: ProducerResults = ProducerResults()

        # the EPC inputs gathered, None without an EPC sector
        self.epc_sector: EpcSector | None

        # increments in service, and in the pipeline before their delivery
        self.increments: list[list[PlantIncrement]]
        self.pipeline: list[list[PlantIncrement]]

        # node maps
        self.fuels: dict[str, Fuel]

    # external methods (DSL attributes) ------------------------------------------------
    @deck_attribute(SECTION_DEFINE, required=True)
    def set_plants(self, value: Plant | list[Plant]) -> None:
        """Set the list of plant types the producer can build."""
        self.plants = assign_reference_list(
            value, NodeTypeID.PLANT, min_length=1, unique=True
        )

    @deck_attribute(SECTION_DEFINE)
    def set_initial_capacity(
        self, value: ScalarArgument | list[ScalarArgument]
    ) -> None:
        """Set the initial capacity of each plant type."""
        entries: list[ScalarArgument] = as_list(value)
        self.initial_capacity = assign_list(
            [as_scalar(entry) for entry in entries],
            type_=NodeTypeID.VARIABLE,
            lower=0.0,
        )

    @deck_attribute(SECTION_DEFINE)
    def set_initial_age_distribution(
        self, value: CurveTableArgument | list[CurveTableArgument]
    ) -> None:
        """Set the initial age distribution of each plant type."""
        entries: list[CurveTableArgument] = as_list(value)
        self.initial_age_distribution = assign_list(
            [as_scalar(entry) for entry in entries],
            type_=NodeTypeID.CURVE,
            lower=0.0,
            allow_expression=False,
        )

    @deck_attribute(SECTION_DEFINE)
    def set_epc_capacity(self, value: float) -> None:
        """Set the capacity of the EPC sector at the first ordering date."""
        self.epc_capacity = assign_value(
            value, lower=0.0, allow_expression=False, allow_infinite=True
        )

    @deck_attribute(SECTION_DEFINE)
    def set_epc_margin(self, value: float) -> None:
        """Set the price of the EPC sector's slots at its normal utilization."""
        self.epc_margin = assign_value(value, lower=0.0, allow_expression=False)

    @deck_attribute(SECTION_DEFINE)
    def set_epc_normal_utilization(self, value: float) -> None:
        """Set the normal utilization of the EPC sector."""
        self.epc_normal_utilization = assign_value(
            value,
            lower=0.0,
            upper=1.0,
            allow_expression=False,
            inclusive_lower=False,
            inclusive_upper=False,
        )

    @deck_attribute(SECTION_DEFINE)
    def set_epc_tiers(self, value: float) -> None:
        """Set the number of utilization tiers of the EPC sector's slot price."""
        self.epc_tiers = assign_integer(value, lower=1)

    @deck_attribute(SECTION_DEFINE)
    def set_epc_maximum_growth(self, value: float) -> None:
        """Set the largest growth of the EPC sector's capacity per year."""
        self.epc_maximum_growth = assign_value(value, lower=0.0, allow_expression=False)

    @deck_attribute(SECTION_DEFINE)
    def set_epc_decay(self, value: float) -> None:
        """Set the share of the EPC sector's capacity lost per year."""
        self.epc_decay = assign_value(
            value, lower=0.0, upper=1.0, allow_expression=False
        )

    @deck_attribute(SECTION_DEFINE)
    def set_epc_idle_share(self, value: float | list[float]) -> None:
        """Set the shares of capacity of the EPC sector's idle bands."""
        entries: list[float] = as_list(value)
        assign_list(entries, lower=0.0, inclusive_lower=False, allow_expression=False)
        self.epc_idle_share, rescaled = assign_fraction_list(entries)

        if rescaled:
            logger.warning(
                "%s: 'EpcIdleShare' is rescaled proportionally to sum to 1.", self
            )

    @deck_attribute(SECTION_DEFINE)
    def set_epc_idle_decay(self, value: float | list[float]) -> None:
        """Set the share of each idle band's capacity lost per year."""
        entries: list[float] = as_list(value)
        self.epc_idle_decay = assign_nondecreasing_list(entries, lower=0.0)

    # external methods (DSL commands) --------------------------------------------------
    @deck_command(SECTION_DEFINE)
    def set_existing_pipeline(self, key: str, value: Forecast) -> None:
        """Set the existing pipeline of a plant."""
        write_matching_keys(
            key,
            assign_value(
                value,
                allow_scalar=False,
                type_=NodeTypeID.FORECAST,
                lower=0.0,
                allow_expression=False,
            ),
            self.existing_pipelines,
        )

    @deck_command()
    def set_allow_plant(self, key: str, value: str) -> None:
        """Set whether a plant may be built."""
        write_matching_keys(
            key, assign_boolean(value), self.allow_plants, allow_empty=True
        )

    @deck_command()
    def set_feed_limit(self, key: str, value: ForecastArgument) -> None:
        """Set the limit on the amount of a feed (feedstock or process) available."""
        write_matching_keys(
            key,
            assign_value(
                as_scalar(value),
                type_=(NodeTypeID.FORECAST, NodeTypeID.VARIABLE),
                lower=0.0,
                allow_infinite=True,
            ),
            self.feed_limits,
        )

    @deck_command()
    def set_export_weight(self, key: str, value: ForecastArgument) -> None:
        """Set the weight with which the fuel production is exported to a port."""
        write_matching_keys(
            key,
            assign_value(
                as_scalar(value),
                type_=(NodeTypeID.FORECAST, NodeTypeID.VARIABLE),
                lower=0.0,
                upper=1.0,
            ),
            self.export_weights,
        )

    # internal methods -----------------------------------------------------------------
    def check_requirements(self) -> None:
        if not has_epc_sector(self.epc_capacity):
            return

        inputs = {
            "EpcMargin": self.epc_margin,
            "EpcNormalUtilization": self.epc_normal_utilization,
            "EpcTiers": self.epc_tiers,
            "EpcMaximumGrowth": self.epc_maximum_growth,
            "EpcDecay": self.epc_decay,
            "EpcIdleShare": self.epc_idle_share,
            "EpcIdleDecay": self.epc_idle_decay,
        }

        for attribute, value in inputs.items():
            if value is None:
                raise UnassignedAttributeError(str(self), attribute)

    def apply_defaults(self) -> None:
        if not self.initial_capacity:
            self.initial_capacity = [Scalar(0.0) for _ in self.plants]

        if not self.initial_age_distribution:
            self.initial_age_distribution = [Scalar(0.0) for _ in self.plants]

        # the EPC inputs are DEFINE-only, so whether the producer has a sector, and
        # its inputs, are fixed from here on
        self.epc_sector = build_epc_sector(self)

    def check_consistency(self) -> None:
        plants = self.plants
        capacity = self.initial_capacity
        ages = self.initial_age_distribution
        existing = self.existing_pipelines.values()
        pipelines = [pipeline for pipeline in existing if pipeline is not None]

        check_lengths_match(self, "Plants", plants, "InitialCapacity", capacity)
        check_lengths_match(self, "Plants", plants, "InitialAgeDistribution", ages)
        check_tables_are_finite(self, "InitialAgeDistribution", ages)
        check_tables_are_nonnegative(self, "InitialAgeDistribution", ages)
        check_tables_are_finite(self, "Pipeline", pipelines)

        # a pipeline is the cumulative capacity committed to, in tons/day
        for pipeline in pipelines:
            check_forecast_is_cumulative(self, "Pipeline", pipeline)

        if self.epc_sector is not None:
            self._check_epc_sector(self.epc_sector)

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
        # a None pipeline means the plant has no committed pipeline, and a None feed
        # limit is read as unlimited
        for plant in self.plants:
            name = plant.name
            self.existing_pipelines.setdefault(name, None)
            self.allow_plants.setdefault(name, True)

        for feed_name in [*feedstocks, *processes]:
            self.feed_limits.setdefault(feed_name, None)

        for port_name in ports:
            self.export_weights.setdefault(port_name, Scalar(0.0))

    def initialize_expectation(
        self,
        length: int,
        feedstocks: dict[str, Feedstock],
        fuels: dict[str, Fuel],
        ports: dict[str, Port],
        processes: dict[str, Process],
    ) -> None:
        plant_names = [plant.name for plant in self.plants]
        sector = self.epc_sector
        idle_bands = 0 if sector is None else len(sector.idle_shares)

        self.expectation = ProducerExpectation(
            length, plant_names, feedstocks, fuels, ports, processes, idle_bands
        )

    def initialize_results(
        self,
        context: ResultsContext,
        feedstock_names: Sequence[str],
        process_names: Sequence[str],
    ) -> None:
        self.results.initialize(context, feedstock_names, process_names)

    def can_produce(self, fuel_name: str) -> bool:
        return fuel_name in self.fuels

    def _check_epc_sector(self, sector: EpcSector) -> None:
        """Raise where the EPC inputs leave the sector's price or capacity undefined."""
        check_lengths_match(
            self,
            "EpcIdleShare",
            sector.idle_shares,
            "EpcIdleDecay",
            sector.idle_decays,
        )

        # the normal utilization must lie on the edge between two tiers
        filled_tiers = sector.tiers * sector.normal_utilization
        if not is_negligible(filled_tiers - round(filled_tiers), filled_tiers):
            raise ValueError(
                f"{self}: EpcNormalUtilization ({sector.normal_utilization}) times"
                f" EpcTiers ({sector.tiers}) must be a whole number."
            )

        # the share idle at the normal utilization must lie within one band, whose
        # idle loss the slot price there reads
        if sector.is_on_idle_edge(sector.normal_idle):
            raise ValueError(
                f"{self}: 1 minus EpcNormalUtilization ({sector.normal_idle}) must"
                f" not lie on an edge of the idle bands of EpcIdleShare"
                f" ({list(sector.idle_shares)})."
            )

        # a fully idle year must leave the capacity no less than nothing, within
        # rounding
        loss = sector.decay + sector.full_idle_loss
        if drop_negligible(loss - 1.0, 1.0) > 0.0:
            raise ValueError(
                f"{self}: EpcDecay ({sector.decay}) plus the loss of a fully idle"
                f" year by EpcIdleShare and EpcIdleDecay ({sector.full_idle_loss})"
                " must not exceed 1."
            )
