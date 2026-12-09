# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Reference and priced system: cost, emissions, served demand and carbon price."""

from __future__ import annotations

import pandas as pd
import pypsa

from smac.accounts import annual_co2_tonnes
from smac.common import load_yaml, locate_network, priced_name, reference_name, scenario_path
from smac.price import read_shadow_price

SECTORS = (
    ("industry", "Industry"),
    ("buildings", "Buildings"),
    ("transport", "Transport"),
    ("aviation", "Aviation"),
    ("maritime", "Shipping"),
)
BUILDING_LOADS = (
    "rural heat",
    "urban central heat",
    "urban decentral heat",
    "electricity",
    "agriculture electricity",
    "agriculture heat",
    "agriculture machinery oil",
    "agriculture machinery electric",
)
DEMAND_COLUMNS = tuple(f"{label.lower()}_twh" for _key, label in SECTORS)


def _weights(network: pypsa.Network) -> pd.Series:
    weightings = network.snapshot_weightings
    column = "objective" if "objective" in weightings.columns else weightings.columns[0]
    return weightings[column]


def _annual_mwh(network: pypsa.Network, names: pd.Index) -> float:
    if len(names) == 0:
        return 0.0
    series = network.get_switchable_as_dense("Load", "p_set")[list(names)]
    return float(series.mul(_weights(network), axis=0).sum().sum())


def served_mwh(network: pypsa.Network, names: pd.Index) -> float:
    """Load energy minus the share of load shedding on the same buses."""
    if len(names) == 0:
        return 0.0
    demanded = _annual_mwh(network, names)
    buses = pd.Index(network.loads.loc[list(names), "bus"].unique())
    on_bus = network.loads.index[network.loads.bus.isin(buses)]
    bus_demand = _annual_mwh(network, on_bus)
    generators = network.generators.index[
        network.generators.carrier.astype(str).eq("load") & network.generators.bus.isin(buses)
    ]
    shed = 0.0
    if len(generators) and not network.generators_t.p.empty:
        present = [name for name in generators if name in network.generators_t.p.columns]
        if present:
            energy = network.generators_t.p[present].mul(_weights(network), axis=0).sum().sum()
            shed = float(max(energy, 0.0))
    if bus_demand > 1e-6:
        shed *= demanded / bus_demand
    return demanded - shed


def _sector_loads(network: pypsa.Network, sector: str) -> pd.Index:
    carriers = network.loads.carrier.astype(str)
    if sector == "industry":
        chosen = carriers.str.contains("industry", case=False) | carriers.eq("NH3")
    elif sector == "buildings":
        chosen = carriers.isin(BUILDING_LOADS)
    elif sector == "transport":
        chosen = carriers.str.startswith("land transport")
    elif sector == "aviation":
        chosen = carriers.eq("kerosene for aviation")
    elif sector == "maritime":
        chosen = carriers.str.startswith("shipping")
    else:
        chosen = pd.Series(False, index=network.loads.index)
    return network.loads.index[chosen]


def sector_demand_mwh(network: pypsa.Network) -> dict[str, float]:
    return {label: served_mwh(network, _sector_loads(network, key)) for key, label in SECTORS}


def carbon_price(year: int) -> float:
    """Carbon price written onto the priced scenario, in EUR/t."""
    block = load_yaml(scenario_path(year))[priced_name(year)]
    return float(block["smac"]["co2_price"])


def comparison_table(year: int) -> pd.DataFrame:
    """One row for the reference and one for the priced system."""
    reference = locate_network(reference_name(year))
    priced = locate_network(priced_name(year))
    shadow = read_shadow_price(reference)
    price = carbon_price(year)
    rows = []
    for label, path in (("Reference", reference), ("Priced", priced)):
        network = pypsa.Network(path)
        capital = float(network.statistics.capex().sum())
        operating = float(network.statistics.opex().sum())
        row = {
            "year": year,
            "system": label,
            "capital_bn": capital / 1e9,
            "operating_bn": operating / 1e9,
            "cost_bn": (capital + operating) / 1e9,
            "emissions_mt": annual_co2_tonnes(network) / 1e6,
            "shadow_eur_per_t": shadow,
            "carbon_price_eur_per_t": price,
        }
        demands = sector_demand_mwh(network)
        for _key, name in SECTORS:
            row[f"{name.lower()}_twh"] = demands[name] / 1e6
        rows.append(row)
        print(f"Read {year} {label}", flush=True)
    return pd.DataFrame(rows)
