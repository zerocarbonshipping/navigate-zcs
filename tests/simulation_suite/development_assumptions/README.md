<!--
SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
SPDX-License-Identifier: Apache-2.0
-->

# Development assumptions

This folder holds placeholder inputs that the model needs while it is being
developed and that Navigate's assumption library, `assumptions/`, does not
yet hold. They are development assumptions, not evidence: each file says so
in its header, and none of them is part of the library.

The library is the one folder a run reads with `-d`, so a deck cannot find
these files by name. A deck that needs one includes it explicitly, by its path
relative to the deck, for example
`Include "../../development_assumptions/<file>.inc"`.

`discount_rate.inc` sets the `DiscountRate` every deck of the suite runs at.
`epc_sector.inc` gives the library's `epc_global` and `epc_bio` an EPC sector
of values chosen as reasonable for the large decks, which include it after
`Load DefaultProducer`.
