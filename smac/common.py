# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Paths and coalition names for the Shapley abatement-cost study."""

from __future__ import annotations

from pathlib import Path

import yaml

from tmac.common import (
    EXCLUSIONS,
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

# Three horizons. The same ten removal orders are used in each.
YEARS = [2030, 2040, 2050]

# The eleven investment groups removed by the sample. Single exclusions are
# the TMAC runs with the same key, so the two stay on one list.
TECHNOLOGIES = tuple(key for key, _label, _title in EXCLUSIONS)
EXCLUSION_LABEL = {key: label for key, label, _title in EXCLUSIONS}
LABELS = {
    "solar": "Solar",
    "onwind": "Onshore wind",
    "offwind": "Offshore wind",
    "nuclear": "Nuclear",
    "batteries": "Batteries",
    "electrolysis": "Electrolysis",
    "renovation": "Renovation",
    "transmission": "Transmission",
    "hydrogen": "Hydrogen network",
    "co2": "CO2 network",
    "heatpumps": "Heat pumps",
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
        return tmac_solved_network_path(exclusion_name(year, EXCLUSION_LABEL[key]))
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
    from tmac.common import dump_yaml as write_yaml

    write_yaml(path, data)
