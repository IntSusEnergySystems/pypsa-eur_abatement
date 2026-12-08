# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Emission wedges and fuel groups used by the TMAC horizon charts."""

from __future__ import annotations

import pandas as pd

from tmac.colors import color

WEDGE_ORDER = (
    "Onshore wind",
    "Solar",
    "Offshore wind",
    "Nuclear",
    "Biomass",
    "Heat pumps",
    "Transport",
    "Hydrogen",
    "Synthetic fuels",
    "DAC",
    "Other",
)
WEDGE_COLORS = {name: color(name) for name in WEDGE_ORDER}
OPEX_ORDER = (
    "Oil",
    "Gas",
    "Biomass",
    "Coal",
    "Nuclear",
    "CO2 sequestration",
    "Synthetic fuels",
    "Other",
)
OPEX_COLORS = {name: color(name) for name in OPEX_ORDER}


def wedge_name(carrier: str) -> str:
    """Group a CO2-carrying link into a wedge on the emissions chart."""
    name = str(carrier).lower()
    if name == "dac" or name.startswith("dac "):
        return "DAC"
    if name in {"electrobiofuels", "fischer-tropsch", "methanolisation", "biomass to liquid", "sabatier"}:
        return "Synthetic fuels"
    if name in {"coal", "coal cc", "ccgt", "ccgt cc", "ocgt", "oil"} or "gas chp" in name:
        return "Power"
    if "boiler" in name:
        return "Heat pumps"
    if any(token in name for token in ("land transport", "shipping", "kerosene", "aviation", "machinery")):
        return "Transport"
    if "biomass" in name or "biogas" in name or "bioliquid" in name:
        return "Biomass"
    if any(token in name for token in ("industry", "naphtha", "process", "refining", "methanol")):
        return "Hydrogen"
    return "Other"


def _opex_group(carrier: str) -> str:
    name = str(carrier).lower()
    if "biomass" in name or "biogas" in name or "bioliquid" in name:
        return "Biomass"
    if name in {"oil", "oil primary"}:
        return "Oil"
    if "coal" in name or "lignite" in name:
        return "Coal"
    if name == "nuclear":
        return "Nuclear"
    if "sequester" in name or name.startswith("co2"):
        return "CO2 sequestration"
    if name in {"electrobiofuels", "fischer-tropsch", "methanolisation", "biomass to liquid", "sabatier"}:
        return "Synthetic fuels"
    if "gas" in name:
        return "Gas"
    if "oil" in name:
        return "Oil"
    return "Other"


def operating_groups(network) -> dict[str, float]:
    """Annual fuel and variable operating cost by group, in EUR/year."""
    totals = {name: 0.0 for name in OPEX_ORDER}
    series = network.statistics.opex()
    if series is None or len(series) == 0:
        return totals
    if isinstance(series.index, pd.MultiIndex) and "carrier" in series.index.names:
        series = series.groupby(level="carrier").sum()
    for carrier, value in series.items():
        totals[_opex_group(str(carrier))] += float(value)
    return totals
