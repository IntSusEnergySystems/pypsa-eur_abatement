# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Shared definitions for the technology marginal abatement cost workflows."""

from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
TMAC_DIR = ROOT / "tmac"
CONFIG_DIR = TMAC_DIR / "config"
SCENARIO_DIR = TMAC_DIR / "scenarios"
RESULTS_DIR = TMAC_DIR / "results"

YEARS = [2025, 2030, 2035, 2040, 2045, 2050]

# Same modelled region as the overnight study. Ireland is not included.
COUNTRIES = [
    "AT",
    "BE",
    "BG",
    "CZ",
    "DE",
    "DK",
    "EE",
    "ES",
    "FI",
    "FR",
    "GR",
    "HR",
    "HU",
    "IT",
    "LT",
    "LU",
    "LV",
    "NL",
    "PL",
    "PT",
    "RO",
    "SE",
    "SI",
    "SK",
]

TECHNOLOGY_DATA_VERSION = "v0.16.0"
RESULTS_PREFIX = "tmac"
ATMOSPHERE_BUS = "co2 atmosphere"
ATMOSPHERE_STORE = "co2 atmosphere"

# One exclusion per run. The key is what the scenario config stores.
EXCLUSIONS = (
    ("solar", "NO-SOLAR", "No solar"),
    ("onwind", "NO-ONWIND", "No onshore wind"),
    ("offwind", "NO-OFFWIND", "No offshore wind"),
    ("nuclear", "NO-NUCLEAR", "No nuclear"),
    ("batteries", "NO-BATTERIES", "No batteries"),
    ("electrolysis", "NO-ELECTROLYSIS", "No electrolysis"),
    ("renovation", "NO-RENOVATION", "No renovation"),
)


def reference_name(year: int) -> str:
    return f"{year}-REF"


def priced_name(year: int) -> str:
    return f"{year}-PRICE"


def exclusion_name(year: int, label: str) -> str:
    return f"{year}-{label}"


def scenario_names(year: int) -> list[str]:
    names = [reference_name(year), priced_name(year)]
    names.extend(exclusion_name(year, label) for _key, label, _title in EXCLUSIONS)
    return names


def config_path(year: int) -> Path:
    return CONFIG_DIR / f"config.{year}.yaml"


def scenario_path(year: int) -> Path:
    return SCENARIO_DIR / f"{year}.yaml"


def solved_network_path(name: str) -> Path:
    year = int(str(name).split("-", 1)[0])
    return ROOT / "results" / RESULTS_PREFIX / name / "networks" / f"solved_{year}.nc"


def load_yaml(path: Path) -> dict:
    with path.open(encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    if not isinstance(data, dict):
        raise ValueError(f"{path} did not contain a mapping.")
    return data


def dump_yaml(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        yaml.safe_dump(data, handle, sort_keys=False, default_flow_style=False)
