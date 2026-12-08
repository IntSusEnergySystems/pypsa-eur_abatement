# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Paths and the technology comparison used by the post-processing."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE_DIR = ROOT / "tsmac"
RESULTS_DIR = PACKAGE_DIR / "results"

YEARS = [2030, 2040, 2050]

# One benchmark for every study technology. The benchmark supplies the same
# annual service and runs flat across the year.
TECHNOLOGIES = (
    {
        "technology": "solar",
        "label": "Solar",
        "service": "electricity",
        "carriers": ("solar", "solar rooftop", "solar-hsat"),
        "fossil": "CCGT",
    },
    {
        "technology": "onwind",
        "label": "Onshore wind",
        "service": "electricity",
        "carriers": ("onwind",),
        "fossil": "CCGT",
    },
    {
        "technology": "offwind",
        "label": "Offshore wind",
        "service": "electricity",
        "carriers": ("offwind-ac", "offwind-dc", "offwind-float"),
        "fossil": "CCGT",
    },
    {
        "technology": "nuclear",
        "label": "Nuclear",
        "service": "electricity",
        "carriers": ("nuclear",),
        "fossil": "CCGT",
    },
    {
        "technology": "batteries",
        "label": "Batteries",
        "service": "electricity",
        "carriers": ("battery", "home battery"),
        "fossil": "OCGT",
    },
    {
        "technology": "electrolysis",
        "label": "Electrolysis",
        "service": "hydrogen",
        "carriers": ("H2 Electrolysis",),
        "fossil": "SMR",
    },
    {
        "technology": "renovation",
        "label": "Renovation",
        "service": "heat",
        "carriers": ("retrofitting",),
        "fossil": "gas boiler",
    },
    {
        "technology": "transmission",
        "label": "Transmission",
        "service": "electricity",
        "carriers": ("AC", "DC"),
        "fossil": "CCGT",
    },
    {
        "technology": "hydrogen",
        "label": "Hydrogen network",
        "service": "hydrogen",
        "carriers": ("H2 pipeline", "H2 pipeline retrofitted", "H2 Store"),
        "fossil": "SMR",
    },
    {
        "technology": "co2",
        "label": "CO2 network",
        "service": "co2",
        "carriers": ("CO2 pipeline",),
        "fossil": "venting",
    },
    {
        "technology": "heatpumps",
        "label": "Heat pumps",
        "service": "heat",
        "carriers": ("heat pump",),
        "fossil": "gas boiler",
    },
)


def priced_network_path(year: int) -> Path:
    return ROOT / "results" / "tmac" / f"{year}-PRICE" / "networks" / f"solved_{year}.nc"


def cost_path(year: int) -> Path:
    return ROOT / "resources" / "tmac" / f"{year}-PRICE" / f"costs_{year}_processed.csv"


def tmac_table_path(year: int) -> Path:
    return ROOT / "tmac" / "results" / f"technology_mac_{year}.csv"
