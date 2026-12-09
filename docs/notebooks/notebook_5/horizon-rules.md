<!--
SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
SPDX-License-Identifier: CC-BY-4.0
-->

# A Horizon study on Colab: the rules

For an assistant adding a Horizon study to a case that already runs in Session 5's
Colab notebook, when the person asks for one. It is not part of the start-up
prompt: the case ends with its Lantern cell, and the study is a step of its own.
`colab-rules.md` still applies ("Where you work", and its tools); this page adds
the study. A draft, kept out of the docs build until Session 5 has a step that
uses it.

## The study, in three cells

Under a markdown heading `## Horizon study`, in this order. Each cell is printed
by `!cd /content/navigate-zcs && python docs/notebooks/notebook_5/_colab_cell.py <cell>`:
paste what it prints, unchanged, as a code cell of its own.

- `_colab_cell.py study`: writes `levers.hor`, Session 1's study (Session 2's
  for the world fleet) fitted to `my_simulation.unc`: 15 runs, and prints the
  cell that writes it, which the person can change and run again. Paste it.
- `_colab_cell.py test`: runs the study with 3 samples, then removes them. Run
  it, and fix `my_simulation.unc`, the levers or the study until it runs clean.
- `_colab_cell.py run`: the full study, a cell whose title starts with *YOUR
  CELL*. Do not run it: it takes several minutes, and the person launches it.

## The levers deck

A deck without `my_simulation.unc` (an example's, or one written whole) needs
one first: the `.nav` with `Include "includes/levers.inc"` last, and in
`levers.inc` a `%NAME%` multiplier on each INVENTED value and on the inputs the
question turns on, three to six levers, as `copper_trade`'s do (a lever
multiplies a Forecast or a Variable). A copied deck keeps only the levers and
switches whose nodes the case still has, as the prompt bank's "Levers and
Horizon studies" says. `_colab_cell.py compare`, with no `NAME=VALUE`, runs the
`.unc` at its reference: it must give the `.nav`'s results.

Run Horizon only through these cells: never import it in Python, and never give
it a `.nav`, `.unc`, `-d`, `--set` or `--parameter`.

## End

Delete the cells you added that failed, then end with this line, on its own:
*Your study is ready. Run the cell marked YOUR CELL in "Horizon study" to launch
it (several minutes).*
