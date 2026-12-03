# SPDX-FileCopyrightText: 2026 Fonden Mærsk Mc-Kinney Møller Center for Zero Carbon Shipping
# SPDX-License-Identifier: Apache-2.0

ENV_NAME := nav

# bash for its `time`, which ends a lint or a deck run with its wall time; the
# pytest suites print their own
SHELL := bash
export TIMEFORMAT := wall time %1Rs

# The tools run from a local .venv, else from the conda env if it exists, else
# from whatever is on PATH. The conda env carries one editable install pointing
# at one checkout, so in any other checkout it imports someone else's source:
# every target that imports navigate depends on own-environment, which refuses
# that.
ifneq ($(wildcard $(CURDIR)/.venv/bin/python),)
  RUN := env PATH="$(CURDIR)/.venv/bin:$$PATH"
else ifeq ($(shell conda env list 2>/dev/null | grep -q "^$(ENV_NAME)[[:space:]]" && echo 1),1)
  RUN := conda run -n $(ENV_NAME)
endif

# The navigate command and the test helpers both prefer this variable to the
# checkout's own folder, so a caller's export would make every run read another
# checkout's assumptions.
export ASSUMPTIONS_DATA_DIR := $(CURDIR)/assumptions

# The interpreter every workload runs through, so that it imports the navigate
# own-environment probes; -P keeps the current directory off sys.path, as the
# installed pytest and navigate commands do.
PYTHON := python -P

# Prints the folder navigate imports from, nothing if it does not import.
NAVIGATE_PATH := $(PYTHON) -c 'import navigate; print(navigate.__path__[0])' 2>/dev/null

.PHONY: help conda-setup pip-setup lint fix check own-environment test-unit \
	test-e2e test-examples test-all compare-results suite suite-probe suite-keep \
	suite-labels suite-report suite-retime docs docs-clean clean

help:  ## Show available targets
	@grep -E '^[a-zA-Z0-9_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-18s\033[0m %s\n", $$1, $$2}'

# The env carries one editable install, so setting it up here would take it
# from the checkout it runs now. A fresh env, or one that runs no checkout or
# this one, may be set up.
conda-setup:  ## Create conda env with Python 3.13 and install package in editable mode
	@if ! command -v conda >/dev/null 2>&1; then \
		echo "Error: conda is not installed or not on PATH."; \
		exit 1; \
	fi
	@where=$$(conda run -n $(ENV_NAME) $(NAVIGATE_PATH)); \
	case "$$where" in \
		"" | "$(CURDIR)/navigate" | */site-packages/navigate) ;; \
		*) echo "Error: the conda env '$(ENV_NAME)' runs the checkout at '$${where%/navigate}'."; \
		   echo "Run 'make pip-setup' for an environment of this checkout's own, or remove the env first to move it here: conda env remove -n $(ENV_NAME)"; \
		   exit 1 ;; \
	esac
	@if conda env list | grep -q "^$(ENV_NAME)[[:space:]]"; then \
		echo "Updating existing '$(ENV_NAME)' environment..."; \
	else \
		echo "Creating '$(ENV_NAME)' environment..."; \
		conda create -n $(ENV_NAME) -c conda-forge python=3.13 pip -y; \
	fi
	@conda run -n $(ENV_NAME) pip install -e ".[dev]" --quiet

# A .venv made on Windows keeps its executables in Scripts/, not bin/, so
# nothing here can run it.
pip-setup:  ## Create this checkout's own .venv with an editable install and the dev extras (no conda)
	@if [ -d .venv/Scripts ]; then \
		echo "Error: .venv is a Windows-layout environment (Scripts/, no bin/), which make cannot use."; \
		echo "Delete it and rerun if nothing on Windows uses it; else run 'make conda-setup', or 'make pip-setup' in a git worktree."; \
		exit 1; \
	fi
	@[ -d .venv ] || python3.13 -m venv .venv
	@.venv/bin/pip install -q -e ".[dev]"

lint:  ## Run ruff, mypy, and REUSE checks
	@time { \
		$(RUN) ruff check navigate tests && \
		$(RUN) ruff format --check navigate tests && \
		$(RUN) mypy navigate && \
		$(RUN) reuse lint; \
	}

fix:  ## Apply ruff's fixes and formatting to navigate/ (tests/ are left to their owners)
	$(RUN) ruff check --fix navigate
	$(RUN) ruff format navigate

check: lint test-unit  ## Lint and unit suite: the check before a pull request

# This checkout's source passes, and so does an installed copy, as in CI's test
# job.
own-environment:
	@where=$$($(RUN) $(NAVIGATE_PATH)); \
	case "$$where" in \
		"$(CURDIR)/navigate" | */site-packages/navigate) ;; \
		*) echo "Error: navigate imports from '$${where:-nowhere}', not from this checkout."; \
		   echo "Run 'make pip-setup' to create this checkout's own environment."; \
		   exit 1 ;; \
	esac

# TESTS selects part of a suite in place of its folder, a file or a test:
# make test-unit TESTS=tests/unit/parser/test_required.py
# The suites run under -q here rather than in pyproject addopts, where a
# caller's own -q would make it -qq, which drops pytest's count line.
test-unit: own-environment  ## Unit + contract tests
	$(RUN) $(PYTHON) -m pytest -q $(or $(TESTS),tests/unit/)

# --maxfail=0 overrides the -x in pyproject addopts: one failing combination
# must not mask the others behind it.
test-e2e: own-environment  ## End-to-end deck tests (attribute coverage + input combinations)
	$(RUN) $(PYTHON) -m pytest -q $(or $(TESTS),tests/end_to_end/) --maxfail=0

# A run's console output shows only when the run fails.
test-examples: own-environment  ## Run simulations/examples
	@time ( \
		for n in 1 2 3; do \
			echo "example_$$n"; \
			deck=simulations/examples/example_$$n/example_$$n.nav; \
			out=$$($(RUN) $(PYTHON) -m navigate $$deck -d ./assumptions) \
				|| { echo "$$out"; exit 1; }; \
		done \
	)

test-all: test-unit test-e2e test-examples  ## Full test suite (pytest suites + examples)

# The base ref, by default the newest dev after a fetch, is checked out into a
# worktree and installed into its own venv, so neither side imports the other's
# source. The base installs with the versions the head's environment holds, so
# the two sides differ only in their code and assumptions: the bunker LP has
# ties, and another solver version can settle them differently. Each is one
# shell command, so a recipe can run it under a trap.
BASE ?= origin/dev

checkout-base = rm -rf $(1) && git worktree prune && \
	git worktree add --detach $(1)/base $(BASE)

install-base = $(RUN) python -m venv $(1)/env && \
	$(RUN) python -m pip list --format=freeze --exclude navigate-zcs \
		> $(1)/constraints.txt && \
	$(1)/env/bin/pip install -q -c $(1)/constraints.txt $(1)/base

# Each side runs its own decks against its own assumptions
# (tests/compare_results.py). CI runs the same comparison on pull requests
# labelled maintenance (.github/workflows/compare-results.yml). The head side
# runs on the interpreter own-environment probes, without -P: the script needs
# its own folder, tests/, on sys.path, and the checkout root is never on it.
COMPARE_DIR := $(CURDIR)/.compare

compare-results: own-environment  ## Compare deck results with another ref: make compare-results BASE=<ref> (default origin/dev)
	git fetch -q origin
	$(call checkout-base,$(COMPARE_DIR))
	$(call install-base,$(COMPARE_DIR))
	$(COMPARE_DIR)/env/bin/python $(COMPARE_DIR)/base/tests/compare_results.py snapshot \
		--assumptions $(COMPARE_DIR)/base/assumptions --out $(COMPARE_DIR)/snapshots/base
	$(RUN) python tests/compare_results.py snapshot --out $(COMPARE_DIR)/snapshots/head
	$(RUN) python tests/compare_results.py diff \
		$(COMPARE_DIR)/snapshots/base $(COMPARE_DIR)/snapshots/head; \
		status=$$?; git worktree remove --force $(COMPARE_DIR)/base; exit $$status

# The simulation suite (tests/simulation_suite/README.md) runs without -P for the
# same reason as compare_results.py: it imports its sibling modules.
SUITE := $(RUN) python tests/simulation_suite/suite.py
SUITE_TIER = $(or $(TIER),quick)
RETIME_DIR := $(CURDIR)/.retime

suite: own-environment  ## Run the simulation suite: make suite [TIER=quick|large] (default quick)
	$(SUITE) run $(SUITE_TIER)

suite-probe: own-environment  ## Run the suite's quick decks with the probe's oil price
	$(SUITE) run probe

suite-keep: own-environment  ## Keep the suite's runs in the store: make suite-keep LABEL=<label> [TIER=<tier>] (default every tier that can be kept)
	$(SUITE) keep $(LABEL) $(if $(TIER),--tier $(TIER))

suite-labels: own-environment  ## List the labels in the suite's store
	$(SUITE) labels

suite-report: own-environment  ## Report what changed between two suite runs: make suite-report A=<label|local> B=<label|local>
	$(SUITE) report $(A) $(B)

# Run times compare only between runs made back to back on one machine: BASE's
# own suite runs the tier from a worktree installed as for compare-results, then
# this checkout's does, and the report compares the two. The trap removes the
# worktree and its venv however the recipe ends.
suite-retime: own-environment  ## Rerun the suite at BASE and here back to back: make suite-retime BASE=<ref> [TIER=quick|large]
	@case "$(SUITE_TIER)" in quick | large) ;; \
		*) echo "Error: suite-retime takes TIER=quick or TIER=large, not '$(SUITE_TIER)'."; \
		   exit 1 ;; \
	esac
	git fetch -q origin
	@git cat-file -e $(BASE):tests/simulation_suite/suite.py 2>/dev/null || { \
		echo "Error: $(BASE) has no simulation suite (tests/simulation_suite/suite.py) to retime."; \
		exit 1; }
	trap 'git worktree remove --force $(RETIME_DIR)/base; rm -rf $(RETIME_DIR)' EXIT; \
		trap 'exit 130' INT TERM; \
		$(call checkout-base,$(RETIME_DIR)) && \
		$(call install-base,$(RETIME_DIR)) && \
		$(RETIME_DIR)/env/bin/python $(RETIME_DIR)/base/tests/simulation_suite/suite.py \
			run $(SUITE_TIER) && \
		$(SUITE) run $(SUITE_TIER) && \
		$(SUITE) report $(RETIME_DIR)/base/tests/simulation_suite/runs local

docs:  ## Stage content and build the documentation site (needs docs/requirements.txt installed)
	$(RUN) $(MAKE) -C docs html

docs-clean:  ## Remove the documentation build output
	$(MAKE) -C docs clean

# git clean -X removes only gitignored files, so tracked files and decks stay.
# simulations/debug/ ignores one's own decks too, so there only the run output
# goes: plots*/ folders, logs, reports and pickles.
clean:  ## Remove build output, test and lint caches, and simulation run output
	rm -rf build dist *.egg-info .eggs .pytest_cache .mypy_cache .ruff_cache \
		.coverage .coverage.* htmlcov .hypothesis $(COMPARE_DIR) $(RETIME_DIR)
	git worktree prune
	git clean -fdX -- navigate/ tests/ docs/_build/ simulations/ \
		':!simulations/debug/'
	[ ! -d simulations/debug ] || find simulations/debug -mindepth 1 \
		\( -type d -name 'plots*' -prune -exec rm -rf {} + \) -o \
		\( -type f \( -name '*.log' -o -name '*.xlsx' -o -name '*.pkl' \
		-o -name '*.png' \) -delete \)
