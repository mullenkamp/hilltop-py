# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

hilltop-py is a Python package for accessing environmental data from Hilltop servers (a data management system used by New Zealand regional councils). It provides both an OOP interface (`Hilltop` class) and a functional interface (`web_service` module).

## Build & Development Commands

```bash
# Install in development mode
uv sync

# Run all tests
uv run pytest

# Run a single test file
uv run pytest hilltoppy/tests/test_mountain_top.py

# Lint (matches CI config)
uv run flake8 . --count --select=E9,F63,F7,F82 --show-source --statistics
uv run flake8 . --count --exit-zero --max-complexity=10 --max-line-length=127 --statistics

# Build docs
cd sphinx && make html
```

## Architecture

### Module Hierarchy

- **`hilltoppy.mountain_top.Hilltop`** — Primary OOP interface (v2 API, recommended). Instantiate with `base_url` and `hts` file name, then call methods like `get_site_list()`, `get_measurement_list()`, `get_data()`.
- **`hilltoppy.web_service`** — Functional interface with standalone functions (`site_list()`, `measurement_list()`, `get_data()`, etc.) that take `base_url` and `hts` as parameters each call.
- **`hilltoppy.utils`** — Shared internals: Pydantic data models (`Site`, `Measurement`, `DataSource`; the enums `TSType`, `DataType` and `Interpolation` are examples only, nothing validates against them), URL building (`build_url()`), XML fetching with retry logic (`get_hilltop_xml()`), and value/timestamp conversion.
- **`hilltoppy.com`** / **`hilltoppy.hilltop`** — Legacy Windows COM-based interfaces (maintained for backward compatibility).

### Data Flow

All interfaces follow the same pattern: build a Hilltop web service URL → HTTP GET with retry (4 attempts, 10/20/30 s apart) → parse XML response with ElementTree → convert to pandas DataFrame.

### Key Conventions

- **Pydantic 2** (`pydantic>=2`) is used for data models
- **Never drop what a server sends without a message.** Servers send type names that no Hilltop document lists, so accept any text; a row that cannot be read is left out with a `logger.warning` that names the site, the datasource and the reason
- Read identifiers, names and units as raw text, never through `convert_value` (it reads the units `m3` as a time of day)
- All public API methods return **pandas DataFrames**
- Functions accept `**kwargs` passed through to `requests` (e.g., `verify=False` for SSL issues)
- NumPy-style docstrings
- `tests/test_offline.py` runs without a network (a fake server); the other tests are **integration tests** that connect to live Hilltop servers (e.g., `http://hilltop.gw.govt.nz/`)

## CI

GitHub Actions runs on push to `dev` and PRs to `master`, testing Python 3.10 to 3.13 with flake8 + pytest.

## Public docs

`sphinx/source/` is published at https://hilltop-py.readthedocs.io. Read the Docs builds `latest` from `master` and `stable` from the newest release tag, and installs hilltop-py from the repository (`.readthedocs.yml`), so the API pages and the example outputs match the commit. Never pin a hilltop-py version in `sphinx/requirements.txt`: until 2.5.0 a pin kept the API pages at 2.3.1. The examples run against GWRC's live server during the build. When behaviour a user sees changes, update `usage.rst` in the same commit.

## Branch Strategy

- `master` — main/release branch (PR target)
- `dev` — active development branch
