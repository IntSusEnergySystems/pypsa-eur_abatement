# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""One colour for each technology, shared by SMAC and CPAC."""

from __future__ import annotations

# The sixteen investment groups. The same colour is used for the technology,
# its exclusion bar and its name on a horizon chart.
TECHNOLOGY_COLORS = {
    "solar": "#eeca3b",
    "onwind": "#54a24b",
    "offwind": "#1b9e77",
    "nuclear": "#6b3fa0",
    "batteries": "#e7298a",
    "electrolysis": "#17becf",
    "renovation": "#e45756",
    "transmission": "#4c78a8",
    "hydrogen": "#b279a2",
    "co2": "#7a0177",
    "heatpumps": "#f58518",
    "dac": "#f4a261",
    "beccs": "#ae017e",
    "efficiency": "#2b8cbe",
    "industry": "#7b3294",
    "ev": "#ce1256",
}

# Groups that are not one of the sixteen, plus the two system runs.
GROUP_COLORS = {
    "Biomass": "#6b8f71",
    "Transport": "#637939",
    "Synthetic fuels": "#b15928",
    "Oil": "#9c755f",
    "Oil refining": "#d8b365",
    "Gas": "#80b1d3",
    "SMR": "#8c564b",
    "Gas plants": "#fb8072",
    "Coal": "#636363",
    "Hydro": "#01665e",
    "Electric boilers": "#386cb0",
    "Other": "#bdbdbd",
    "REF": "#222222",
    "PRICE": "#9e9ac8",
}

_ALIASES = {
    "NO-SOLAR": "solar",
    "NO-ONWIND": "onwind",
    "NO-OFFWIND": "offwind",
    "NO-NUCLEAR": "nuclear",
    "NO-BATTERIES": "batteries",
    "NO-ELECTROLYSIS": "electrolysis",
    "NO-RENOVATION": "renovation",
    "NO-TRANSMISSION": "transmission",
    "NO-HYDROGEN": "hydrogen",
    "NO-CO2": "co2",
    "NO-HEATPUMPS": "heatpumps",
    "NO-DAC": "dac",
    "NO-BECCS": "beccs",
    "NO-EFFICIENCY": "efficiency",
    "NO-INDUSTRY": "industry",
    "NO-EV": "ev",
    "Electric vehicles": "ev",
    "EV": "ev",
    "Solar": "solar",
    "Onshore wind": "onwind",
    "Offshore wind": "offwind",
    "Nuclear": "nuclear",
    "Battery": "batteries",
    "Batteries": "batteries",
    "Electrolysis": "electrolysis",
    "Retrofitting": "renovation",
    "Renovation": "renovation",
    "Hydrogen": "hydrogen",
    "Heat pumps": "heatpumps",
    "Grid": "transmission",
    "DAC": "dac",
    "BECCS": "beccs",
    "CO2 sequestration": "beccs",
    "Efficiency": "efficiency",
    "Industrial efficiency": "industry",
    "Oil boilers": "Oil",
    "Gas boilers": "Gas",
    "Networks": "transmission",
    "CO2": "co2",
    "CO2 network": "co2",
}

COLORS = {**TECHNOLOGY_COLORS, **GROUP_COLORS}


def color(name: str) -> str:
    """Return the shared colour for a technology, exclusion or chart group."""
    key = _ALIASES.get(name, name)
    try:
        return COLORS[key]
    except KeyError as exc:
        raise KeyError(f"No colour for {name!r}.") from exc


def _colours_are_unique() -> None:
    values = list(COLORS.values())
    if len(values) != len(set(values)):
        raise RuntimeError("Two technologies share a colour.")


_colours_are_unique()
