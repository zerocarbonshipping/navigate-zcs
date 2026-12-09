# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: CC-BY-4.0

# NO_GLOBAL_STANDARD = 0 - the IMO measure covers the international fleets, as in the proposal.

Regulation "imo_nzf" {
    set_include_vessel("*_international", TRUE)
}
