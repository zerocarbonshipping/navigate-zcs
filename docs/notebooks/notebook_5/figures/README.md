<!--
SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
SPDX-License-Identifier: CC-BY-4.0
-->

# Case pictures for explanation notebooks

The map code an assistant reuses to draw the picture at the top of a case's
`explore.ipynb` (see `building-a-deck.md`, "Then offer an explanation notebook").
This folder is not documentation: it is excluded from the Sphinx build. The
scripts need matplotlib, for its font metrics.

| File | What it is |
|---|---|
| `make_gulf_asia_map.py` | A case map on real ports: Ras Tanura to Ningbo. Import it as a module for its basemap, its label solver and its check that the voyage stays at sea. |
| `make_two_fleets_schematic.py` | A schematic for a deck without geography: two fleets on one route. |
| `ne_110m_countries.geojson` | The basemap: Natural Earth 1:110m countries, public domain. |
| `render_map_png.py` | Rasterises an SVG to a PNG with headless Chrome, Chromium or Microsoft Edge. |

Run as they are, the two scripts write their SVG next to themselves, and
`python render_map_png.py gulf_asia_tanker` turns it into a PNG. A case's own
`figures/make_case_map.py` sets `render_map_png.STATIC` and `render_map_png.HERE`
to its own folder instead, so that nothing is written here.

## What the map code checks

It cannot see its own output, so it verifies instead of assuming, and raises
rather than draw something broken:

- **the voyage stays at sea.** Every waypoint and a dense sample along every leg
  is ray-cast against the country polygons. Narrow water a 1:110m basemap cannot
  resolve (the Panama Canal, the Strait of Malacca) is listed in
  `SEA_EXEMPT_BOXES`, which exempts the check, not the route.
- **no label collides.** Every text box is measured with real font metrics,
  padded, and required to clear every other box. The solver tries a list of
  candidate offsets per label and raises if none is free.

## Why a PNG, as one string

An uploaded notebook is untrusted, and Jupyter and Colab strip SVG and HTML
outputs of untrusted notebooks until a cell is run. Markdown images are exempt,
so the picture travels in a markdown cell as a base64 PNG.

The payload is **one string in one `source` entry**, so the `.ipynb` holds one very
long line. Do not split it across `source` entries: Python's `nbformat` joins
them back, but JupyterLab and VS Code add a newline after each entry, and a
markdown image link cannot contain a newline, so the picture silently fails to
render.
