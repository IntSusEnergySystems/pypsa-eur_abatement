# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Attribute the fall in atmosphere CO2 along the carbon-price ladder.

The baseline is the lowest price, where the system is paid to emit. Each
higher price is compared with that baseline. Power-sector CO2 is shared across
the clean generators that increased. The bands are scaled so they sum to the
change in the atmosphere store, including a store level below zero.
"""

from __future__ import annotations

import pandas as pd
import pypsa

from smac.accounts import annual_co2_tonnes, represented_years

BANDS = (
    "Onshore wind",
    "Solar",
    "Offshore wind",
    "Nuclear",
    "Heat pumps",
    "Renovation",
    "Electrolysis",
    "Hydrogen",
    "DAC",
    "Transport",
    "Biomass",
    "Other",
)

_POWER = ("Onshore wind", "Solar", "Offshore wind", "Nuclear")
_GENERATORS = {
    "Onshore wind": ("onwind",),
    "Solar": ("solar", "solar rooftop", "solar-hsat"),
    "Offshore wind": ("offwind-ac", "offwind-dc", "offwind-float"),
    "Nuclear": ("nuclear",),
}


def wedge_name(carrier: str) -> str:
    name = str(carrier).lower()
    if name == "dac" or name.startswith("dac "):
        return "DAC"
    if "heat pump" in name:
        return "Heat pumps"
    if "retrofit" in name:
        return "Renovation"
    if "electrolys" in name:
        return "Electrolysis"
    if name in {"coal", "coal cc", "ccgt", "ccgt cc", "ocgt", "oil", "lignite"} or "gas chp" in name:
        return "Power"
    if any(token in name for token in ("land transport", "shipping", "kerosene", "aviation", "machinery")):
        return "Transport"
    if "biomass" in name or "biogas" in name or "bioliquid" in name:
        return "Biomass"
    if any(token in name for token in ("industry", "naphtha", "process", "hydrogen", "h2")):
        return "Hydrogen"
    return "Other"


def _carrier_co2_tonnes(network: pypsa.Network) -> pd.Series:
    """Annual CO2 added to the atmosphere by link carrier."""
    weight = network.snapshot_weightings["objective"]
    years = represented_years(network)
    table = network.links
    pieces = []
    for column in [item for item in table.columns if str(item).startswith("bus")]:
        port = "p" if column == "bus" else "p" + column[3:]
        flows = getattr(network.links_t, port, None)
        if flows is None or flows.empty:
            continue
        connected = [
            item
            for item in table.index[table[column].astype(str).eq("co2 atmosphere")]
            if item in flows.columns
        ]
        if not connected:
            continue
        annual = -(flows[connected].mul(weight, axis=0).sum() / years)
        pieces.append(annual.groupby(table.loc[annual.index, "carrier"].astype(str)).sum())
    if not pieces:
        return pd.Series(dtype=float)
    grouped = pd.concat(pieces).groupby(level=0).sum()
    return grouped.groupby(grouped.index.map(wedge_name)).sum()


def _generation_mwh(network: pypsa.Network) -> dict[str, float]:
    weight = network.snapshot_weightings["objective"]
    years = represented_years(network)
    table = network.generators
    produced = {}
    for label, carriers in _GENERATORS.items():
        names = table.index[table["carrier"].astype(str).isin(carriers)] if len(table) else []
        if len(names) == 0 or years <= 0.0:
            produced[label] = 0.0
            continue
        energy = network.generators_t.p.reindex(columns=names).fillna(0.0).mul(weight, axis=0).sum().sum()
        produced[label] = float(energy) / years
    return produced


def attribute(baseline: dict, current: dict) -> dict[str, float]:
    """Tonnes avoided since the baseline, scaled to the atmosphere-store change.

    A negative total means the store rose. A total larger than the baseline
    store means the later system is net negative.
    """
    change = baseline["carriers"].subtract(current["carriers"], fill_value=0.0)
    power = float(change.pop("Power")) if "Power" in change.index else 0.0
    extra = {
        name: max(0.0, current["generation"].get(name, 0.0) - baseline["generation"].get(name, 0.0))
        for name in _POWER
    }
    extra_total = sum(extra.values())
    bands = {name: float(change.get(name, 0.0)) for name in BANDS}
    if extra_total > 0.0 and power > 0.0:
        for name, value in extra.items():
            bands[name] = bands.get(name, 0.0) + power * value / extra_total
    else:
        bands["Other"] = bands.get("Other", 0.0) + power
    target = float(baseline["store"]) - float(current["store"])
    raw = sum(bands.values())
    if raw == 0.0:
        bands["Other"] = target
        return bands
    return {name: value * target / raw for name, value in bands.items()}


def snapshot(network: pypsa.Network) -> dict:
    return {
        "store": annual_co2_tonnes(network),
        "carriers": _carrier_co2_tonnes(network),
        "generation": _generation_mwh(network),
    }
