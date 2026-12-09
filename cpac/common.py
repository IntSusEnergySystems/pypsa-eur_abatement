# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Price ladder for the carbon-price abatement curve.

The ladder is separate from SMAC. It does not freeze technologies and it does
not read SMAC scenario files. Negative prices are included so the curve can
start to the left of zero, where the first reductions have a negative cost.
"""

from __future__ import annotations

from pathlib import Path

from smac.common import YEARS, dump_yaml, load_yaml

ROOT = Path(__file__).resolve().parents[1]
CPAC_DIR = ROOT / "cpac"
CONFIG_DIR = CPAC_DIR / "config"
SCENARIO_DIR = CPAC_DIR / "scenarios"
RESULTS_DIR = CPAC_DIR / "results"
RESULTS_PREFIX = "cpac"

# EUR/t. Negative prices pay the system to emit and lift the baseline.
PRICES = (-50, -25, 0, 25, 50, 75, 100, 150, 200, 300, 400, 500, 700)


def price_token(price: int) -> str:
    if price < 0:
        return f"m{abs(price)}"
    return str(price)


def scenario_name(year: int, price: int) -> str:
    return f"{year}-CPAC-{price_token(price)}"


def config_path(year: int) -> Path:
    return CONFIG_DIR / f"config.{year}.yaml"


def scenario_path(year: int) -> Path:
    return SCENARIO_DIR / f"{year}.yaml"


def solved_network_path(year: int, price: int) -> Path:
    name = scenario_name(year, price)
    return ROOT / "results" / RESULTS_PREFIX / name / "networks" / f"solved_{year}.nc"


__all__ = [
    "PRICES",
    "RESULTS_DIR",
    "YEARS",
    "config_path",
    "dump_yaml",
    "load_yaml",
    "price_token",
    "scenario_name",
    "scenario_path",
    "solved_network_path",
]
