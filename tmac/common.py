# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Shared definitions for the technology marginal abatement cost workflows."""

from __future__ import annotations

from pathlib import Path

import yaml

# YAML 1.1 reads these words as booleans. "NO" is Norway.
_YAML_BOOL = {"yes", "no", "true", "false", "on", "off", "y", "n"}


class _Dumper(yaml.SafeDumper):
    pass


def _represent_str(dumper, data: str):
    if data.lower() in _YAML_BOOL:
        return dumper.represent_scalar("tag:yaml.org,2002:str", data, style="'")
    return yaml.representer.SafeRepresenter.represent_str(dumper, data)


_Dumper.add_representer(str, _represent_str)

ROOT = Path(__file__).resolve().parents[1]
TMAC_DIR = ROOT / "tmac"
CONFIG_DIR = TMAC_DIR / "config"
SCENARIO_DIR = TMAC_DIR / "scenarios"
RESULTS_DIR = TMAC_DIR / "results"

YEARS = [2030, 2040, 2050]

# EU without Cyprus and Malta, plus the United Kingdom, Norway and Switzerland.
COUNTRIES = [
    "AT",
    "BE",
    "BG",
    "CH",
    "CZ",
    "DE",
    "DK",
    "EE",
    "ES",
    "FI",
    "FR",
    "GB",
    "GR",
    "HR",
    "HU",
    "IE",
    "IT",
    "LT",
    "LU",
    "LV",
    "NL",
    "NO",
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

# One 2025 run. It keeps historic capacity and is the baseline of the horizon charts.
HISTORIC_YEAR = 2025
HISTORIC_NAME = "2025-HISTORIC"

# One exclusion per run. The key is what the scenario config stores.
# Transmission, the hydrogen network, the CO2 network and heat pumps are the
# same groups the Shapley sample removes.
EXCLUSIONS = (
    ("solar", "NO-SOLAR", "No solar"),
    ("onwind", "NO-ONWIND", "No onshore wind"),
    ("offwind", "NO-OFFWIND", "No offshore wind"),
    ("nuclear", "NO-NUCLEAR", "No nuclear"),
    ("batteries", "NO-BATTERIES", "No batteries"),
    ("electrolysis", "NO-ELECTROLYSIS", "No electrolysis"),
    ("renovation", "NO-RENOVATION", "No renovation"),
    ("transmission", "NO-TRANSMISSION", "No transmission"),
    ("hydrogen", "NO-HYDROGEN", "No hydrogen network"),
    ("co2", "NO-CO2", "No CO2 network"),
    ("heatpumps", "NO-HEATPUMPS", "No heat pumps"),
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


def dump_text(data: dict) -> str:
    return yaml.dump(data, Dumper=_Dumper, sort_keys=False, default_flow_style=False)


def dump_yaml(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(dump_text(data), encoding="utf-8")
