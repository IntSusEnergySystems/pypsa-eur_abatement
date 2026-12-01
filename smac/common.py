# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Paths and coalition names for the Shapley abatement-cost study."""

from __future__ import annotations

from pathlib import Path

import yaml

from tmac.common import (
    exclusion_name,
    priced_name,
    solved_network_path as tmac_solved_network_path,
)

ROOT = Path(__file__).resolve().parents[1]
SMAC_DIR = ROOT / "smac"
CONFIG_DIR = SMAC_DIR / "config"
SCENARIO_DIR = SMAC_DIR / "scenarios"
RESULTS_DIR = SMAC_DIR / "results"
RESULTS_PREFIX = "smac"

# Three horizons. The same five removal orders are used in each.
YEARS = [2030, 2040, 2050]

# Same seven investment groups as TMAC, in the exclusion-key spelling.
TECHNOLOGIES = (
    "solar",
    "onwind",
    "offwind",
    "nuclear",
    "batteries",
    "electrolysis",
    "renovation",
)
LABELS = {
    "solar": "Solar",
    "onwind": "Onshore wind",
    "offwind": "Offshore wind",
    "nuclear": "Nuclear",
    "batteries": "Batteries",
    "electrolysis": "Electrolysis",
    "renovation": "Renovation",
}


def config_path(year: int) -> Path:
    return CONFIG_DIR / f"config.{year}.yaml"


def scenario_path(year: int) -> Path:
    return SCENARIO_DIR / f"{year}.yaml"


def scenario_name(year: int, removed: frozenset[str] | set[str]) -> str:
    """Name of a combined-removal scenario. Single removals stay in TMAC."""
    if len(removed) < 2:
        raise ValueError("Combined scenarios freeze at least two technologies.")
    keys = "+".join(sorted(removed))
    return f"{year}-SMAC-{keys}"


def coalition_path(year: int, removed: frozenset[str] | set[str]) -> Path:
    """Solved network for the technologies in ``removed`` being frozen.

    Nothing frozen is the TMAC priced run. One frozen technology is that
    year's TMAC exclusion. Two or more are solved by this study.
    """
    frozen = frozenset(removed)
    unknown = frozen.difference(TECHNOLOGIES)
    if unknown:
        raise ValueError(f"Unknown technology {sorted(unknown)!r}.")
    if not frozen:
        return tmac_solved_network_path(priced_name(year))
    if len(frozen) == 1:
        key = next(iter(frozen))
        label = {
            "solar": "NO-SOLAR",
            "onwind": "NO-ONWIND",
            "offwind": "NO-OFFWIND",
            "nuclear": "NO-NUCLEAR",
            "batteries": "NO-BATTERIES",
            "electrolysis": "NO-ELECTROLYSIS",
            "renovation": "NO-RENOVATION",
        }[key]
        return tmac_solved_network_path(exclusion_name(year, label))
    return solved_network_path(scenario_name(year, frozen))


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
