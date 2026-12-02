<!--
SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
SPDX-License-Identifier: CC-BY-4.0
-->

# Reference scenarios

This folder contains the five scenarios shipped with Navigate: business as usual and four proposals for the GHG Fuel
Intensity (GFI) requirement of the IMO Net-Zero Framework, submitted to MEPC 85 and ISWG-GHG 23.

| Scenario | IMO measure |
|---|---|
| `business_as_usual` | None: EU ETS and FuelEU Maritime only |
| `mepc_85_3_8` | MEPC 85/3/8 (Australia, Canada, South Africa and United Kingdom), the GFI as approved |
| `iswg_ghg_23_2_6` | ISWG-GHG 23/2/6 (Norway), with the multiplier for zero- and near-zero-emission fuels |
| `mepc_85_7_30` | MEPC 85/7/30 (Djibouti et al.), five-yearly targets and detention in place of remedial units |
| `mepc_85_3_17` | MEPC 85/3/17 (Liberia), a slower target path and detention in place of remedial units |

Each proposal deck is `business_as_usual` with one file added from `0_includes/`, so it differs from business as usual
only by its IMO measure. Every proposal is the regulation `imo_nzf`, so its results compare across decks. The header of
each file in `0_includes/` states what the proposal sets and how it is translated into Navigate.

The scenarios show the proposals as modelled with Navigate's default assumptions. They do not represent the Center's
view on likely future decarbonization scenarios or expectations on future regulation.

## Runtime

A full scenario run takes roughly 20 minutes on the bundled open-source HiGHS solver
(faster with a licensed Gurobi installation, see `--solver`). For a quicker first run, start
with the smaller decks in `simulations/examples/` or the tutorials.
