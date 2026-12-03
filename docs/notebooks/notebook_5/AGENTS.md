<!--
SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
SPDX-License-Identifier: CC-BY-4.0
-->

# Maintaining Session 5 and the prompt bank

This folder holds Session 5 (`notebook_5.ipynb`), the guide every deck-building
assistant reads (`building-a-deck.md`), the prompt bank (`prompt-bank.md`, kept
out of the docs build) and the map code the explanation notebooks reuse
(`figures/`). This file is for whoever edits them; it is excluded from the build.

## What goes where

- A rule every deck shares goes in `building-a-deck.md`, once; a prompt keeps only
  its case. A prompt that restates the guide is longer and drifts from it.
- A lesson goes into the guide only when it recurs or has been checked against
  the code on the branch. Say what Navigate is meant to do; a bug is raised as an
  issue, not described in the guide.
- Every prompt is as short as it can be while its test still passes, the start-up
  prompt above all: a participant should be able to write it.
- The prompts must work on smaller models: test every change on Haiku. A new
  prompt or a change to the start-up prompt or the case-sheet process also gets
  one run on Sonnet or Opus, which fail by initiative (changing INVENTED numbers,
  adding fleets or policies, writing files before the case sheet is approved).

## How much to test

Test before each workshop, not after each edit. Each full prompt carries a
`<!-- tested-prompt: … -->` fingerprint of the text that last passed;
`python docs/notebooks/notebook_5/_prompt_hashes.py` lists the ones changed since,
and `--record <slug>` records a prompt that passed.

| What | When | Builds |
|---|---|---|
| Start-up chain on a new specific trade | before every workshop | 1 Haiku |
| Start-up chain on a new regional or global case, taking turns | before every workshop | 1 Haiku |
| A full prompt, run directly | when its text changed, or a guide line it relies on | 1 Haiku each |
| A variant | not on its own: it inherits its model's test | - |
| The whole chain, every family, with one Sonnet run | when the start-up prompt, the case-sheet process or a family changes | about 7-10 |

A chain test hands the start-up prompt, with a case worded differently from any
entry, to a fresh assistant; checks that the full prompt it writes carries every
instruction of the start-up prompt; then hands that full prompt to another fresh
assistant and checks the build.

A prompt whose deck is in the repository is checked against that deck: the copper
trade against `docs/notebooks/notebook_1/copper_trade/example_4.nav`, Session 2's
against `docs/notebooks/notebook_2/global_case/basecase_mid_regulation.nav` with
`--set GRID=coarse`, the three example rebuilds against `simulations/examples/`.
Compare the headline numbers of the two results files (well-to-wake emissions
first year, last year and summed, energy and fuel mix in the last year); a
rebuild passes within 0.2 %.

Give every tester the same rules: work in a worktree at the branch's commit; do
not open the reference deck or the prompt's bank entry unless the prompt says so;
run decks with `python -m navigate <deck>.nav -d ./assumptions`, and Lantern and
Horizon with `python -m lantern` and `python -m horizon`, never their `.exe`
launchers, which some managed laptops refuse to start; ask nothing and commit
nothing. Ask for a report of one page at most: the answer the prompt asks
for, each deck's warning and error counts, the problems hit, what was unclear, and
the files written.
