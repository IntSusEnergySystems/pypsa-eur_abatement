# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Keep today's thermal fleet as a lower bound.

The sector model adds these plants as extendable links and does not copy
the power-plant inventory onto them. This restores that inventory, by
country, for one planning year. Hard coal and lignite share the coal link.
Link capacity is fuel input, so electric megawatts are divided by the link
efficiency. New investment stays allowed.
"""

from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
import pandas as pd

from macc.common import ROOT

LOGGER = logging.getLogger(__name__)

POWERPLANTS = ROOT / "resources" / "powerplants.csv"
# Inventory fuel and technology -> link carrier. Gas follows
# scripts/build_powerplants.py: steam turbines are combined-cycle plants.
FUEL_CARRIER = {
    "Hard Coal": "coal",
    "Lignite": "coal",
    "Oil": "oil",
    "Bioenergy": "urban central solid biomass CHP",
}


def _link_carrier(fuel: str, technology: str) -> str | None:
    if fuel == "Natural Gas":
        if technology in {"OCGT", "Combustion Engine"}:
            return "OCGT"
        return "CCGT"
    return FUEL_CARRIER.get(fuel)


def existing_gas_capacity(path: Path, year: int, countries: set[str]) -> pd.Series:
    """Electric MW still operating in ``year``, by country and link carrier."""
    plants = pd.read_csv(
        path,
        usecols=["Fueltype", "Technology", "Country", "Capacity", "DateIn", "DateOut"],
    )
    plants = plants.loc[plants["Country"].isin(countries)].copy()
    plants["carrier"] = [
        _link_carrier(fuel, technology)
        for fuel, technology in zip(plants["Fueltype"], plants["Technology"], strict=False)
    ]
    plants = plants.loc[plants["carrier"].notna()]
    operating = plants["DateOut"].isna() | (plants["DateOut"] >= year)
    commissioned = plants["DateIn"].isna() | (plants["DateIn"] <= year)
    plants = plants.loc[operating & commissioned]
    if plants.empty:
        return pd.Series(dtype=float)
    grouped = plants.groupby(["Country", "carrier"])["Capacity"].sum()
    grouped.index = grouped.index.set_names(["country", "carrier"])
    return grouped


def _link_country(network, idx: pd.Index) -> pd.Series:
    links = network.links.loc[idx]
    bus = links["bus1"].where(links["bus1"].isin(network.buses.index), links["bus0"])
    return bus.map(network.buses.country)


def apply_existing_gas(network, year: int, path: Path = POWERPLANTS) -> float:
    """Set thermal ``p_nom_min`` from the power-plant inventory.

    Returns the electric MW kept. Countries with no operating plants stay
    at zero. A missing inventory file is an error, so a solve cannot
    silently drop the fleet.
    """
    if not path.exists():
        raise FileNotFoundError(f"Power plant inventory not found: {path}")
    countries = set(network.buses.country.dropna().astype(str))
    countries.discard("")
    capacity = existing_gas_capacity(path, int(year), countries)
    if capacity.empty:
        LOGGER.info("No existing thermal capacity is operating in %s.", year)
        return 0.0
    if "carrier" not in network.links.columns:
        raise ValueError("The network links have no carrier column.")

    kept = 0.0
    carriers = capacity.index.get_level_values("carrier").unique()
    for carrier in carriers:
        idx = network.links.index[network.links["carrier"].eq(carrier)]
        if len(idx) == 0:
            LOGGER.warning("No %s links, so existing %s capacity was not applied.", carrier, carrier)
            continue
        country = _link_country(network, idx)
        present = set(country.dropna().astype(str))
        wanted = capacity.xs(carrier, level="carrier") if carrier in capacity.index.get_level_values("carrier") else pd.Series(dtype=float)
        missing = sorted(set(wanted[wanted > 1.0].index.astype(str)) - present)
        if missing:
            LOGGER.warning("Existing %s has no link in: %s", carrier, ", ".join(missing))
        for code, links in country.groupby(country):
            if pd.isna(code) or str(code) not in wanted.index:
                continue
            electric = float(wanted.loc[code])
            if electric <= 0:
                continue
            share = electric / len(links)
            efficiency = network.links.loc[links.index, "efficiency"].astype(float).clip(lower=1e-6)
            fuel = share / efficiency
            network.links.loc[links.index, "p_nom_min"] = fuel.to_numpy()
            current = network.links.loc[links.index, "p_nom"].astype(float)
            network.links.loc[links.index, "p_nom"] = np.maximum(current.to_numpy(), fuel.to_numpy())
            if "p_nom_max" in network.links.columns:
                ceiling = network.links.loc[links.index, "p_nom_max"].astype(float)
                short = ceiling < fuel
                if short.any():
                    network.links.loc[links.index[short.to_numpy()], "p_nom_max"] = fuel.loc[short].to_numpy()
            kept += electric
    LOGGER.info(
        "Kept %.1f GW of existing thermal plants in %s.",
        kept / 1e3,
        year,
    )
    return kept
