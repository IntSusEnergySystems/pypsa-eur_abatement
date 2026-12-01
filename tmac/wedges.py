# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Emission wedges and fuel groups used by the TMAC horizon charts."""

from __future__ import annotations

import pandas as pd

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
WEDGE_COLORS = {
    "Onshore wind": "#1d6a8a",
    "Solar": "#e6b325",
    "Offshore wind": "#2a9d8f",
    "Nuclear": "#6b3fa0",
    "Biomass": "#6b8f71",
    "Heat pumps": "#e76f51",
    "Transport": "#588157",
    "Hydrogen": "#48cae4",
    "Synthetic fuels": "#9b5de5",
    "DAC": "#f4a261",
    "Other": "#b0b0b0",
}
OPEX_ORDER = (
    "Oil",
    "Gas",
    "Biomass",
    "Coal",
    "Nuclear",
    "Other",
)
OPEX_COLORS = {
    "Oil": "#9c755f",
    "Gas": "#f58518",
    "Biomass": "#6b8f71",
    "Coal": "#4d4d4d",
    "Nuclear": "#6b3fa0",
    "Other": "#b0b0b0",
}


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
    if "gas" in name:
        return "Gas"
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
