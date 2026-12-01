# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Capacity, generation, fuel and cost rows for one solved TMAC network."""

from __future__ import annotations

import pandas as pd

from tmac.metrics import annual_co2_tonnes

MWH_TO_TWH = 1e-6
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
AVIATION_LOADS = ("kerosene for aviation",)
CONSUMPTION_SECTORS = (
    ("industry", "Industry"),
    ("buildings", "Residential and tertiary"),
    ("transport", "Transport"),
    ("aviation", "International aviation"),
    ("maritime", "International maritime"),
)
PLANT_LABELS = {
    "nuclear": "Nuclear",
    "biomass": "Biomass",
    "hydro_lakes": "Hydro lakes",
    "ror": "Run of river",
    "onwind": "Onshore wind",
    "offwind": "Offshore wind",
    "solar": "Solar",
    "geothermal": "Geothermal",
    "coal": "Coal",
    "oil": "Oil",
    "gas": "Gas",
    "hydrogen_power": "Hydrogen",
}
COMPARISON_COMPONENTS = {
    "nuclear": [("generators", "nuclear", True)],
    "biomass": [
        ("links", "urban central solid biomass CHP", False),
        ("links", "urban central solid biomass CHP CC", False),
    ],
    "hydro_lakes": [("storage_units", "hydro", True)],
    "ror": [("generators", "ror", True)],
    "onwind": [("generators", "onwind", True)],
    "offwind": [
        ("generators", "offwind-ac", True),
        ("generators", "offwind-dc", True),
        ("generators", "offwind-float", True),
    ],
    "solar": [
        ("generators", "solar", True),
        ("generators", "solar rooftop", True),
        ("generators", "solar-hsat", True),
    ],
    "geothermal": [("generators", "geothermal", True)],
    "coal": [("links", "coal", False), ("links", "coal CC", False)],
    "oil": [("links", "oil", False)],
    "gas": [
        ("links", "CCGT", False),
        ("links", "OCGT", False),
        ("links", "CCGT CC", False),
        ("links", "urban central gas CHP", False),
        ("links", "urban central gas CHP CC", False),
    ],
    "hydrogen_power": [("links", "H2 turbine", False)],
}
COST_GROUPS = {
    "Solar": ["solar", "Solar", "solar rooftop", "solar-hsat"],
    "Onshore wind": ["onwind", "Onshore Wind"],
    "Offshore wind": [
        "offwind-ac",
        "offwind-dc",
        "offwind-float",
        "Offshore Wind (AC)",
        "Offshore Wind (DC)",
        "Offshore Wind (Floating)",
    ],
    "Nuclear": ["nuclear", "Nuclear"],
    "Coal": ["coal", "lignite", "Lignite", "coal CC"],
    "Gas": [
        "CCGT",
        "OCGT",
        "CCGT CC",
        "Combined-Cycle Gas",
        "Open-Cycle Gas",
        "Combined-Cycle Gas CC",
        "gas",
        "urban central gas CHP",
        "urban central gas CHP CC",
    ],
    "Oil": ["oil", "oil primary"],
    "Hydro": ["ror", "hydro", "Run of River", "Reservoir & Dam"],
    "Biomass": ["urban central solid biomass CHP", "urban central solid biomass CHP CC"],
    "Electrolysis": ["H2 Electrolysis"],
    "Battery": ["battery", "Battery Storage", "home battery"],
    "Hydrogen": ["H2 Store", "H2 turbine"],
    "Heat pumps": [
        "rural air heat pump",
        "rural ground heat pump",
        "urban central air heat pump",
        "urban decentral air heat pump",
    ],
}
SERIES_LABELS: dict[str, str] = {}


def _metric(year, step, reduction, group, item, unit, value) -> dict:
    return {
        "year": year,
        "scenario": f"{year}-{step}",
        "step": step,
        "reduction": reduction,
        "label": SERIES_LABELS[step],
        "group": group,
        "item": item,
        "unit": unit,
        "value": value,
    }


def _matching(network, table: pd.DataFrame, carrier: str, country: str) -> pd.Index:
    subset = table.loc[table["carrier"] == carrier]
    if subset.empty:
        return subset.index
    bus = subset["bus"] if "bus" in subset.columns else subset["bus1"].where(subset["bus1"].isin(network.buses.index), subset["bus0"])
    return subset.index[bus.map(network.buses.country).eq(country)]


def _weights(network) -> pd.Series:
    weightings = network.snapshot_weightings
    if "generators" in weightings.columns:
        return weightings.generators
    return weightings.iloc[:, 0]


def _dispatched(network, panel: pd.DataFrame, names: pd.Index) -> pd.Series:
    present = [name for name in names if name in panel.columns]
    if not present:
        return pd.Series(dtype=float)
    return panel[present].mul(_weights(network), axis=0).sum()


def _electric_mw(network, country: str, plant: str) -> float:
    total = 0.0
    for table_name, carrier, direct in COMPARISON_COMPONENTS[plant]:
        table = getattr(network, table_name)
        names = _matching(network, table, carrier, country)
        if len(names) == 0:
            continue
        column = "p_nom_opt" if "p_nom_opt" in table.columns else "p_nom"
        power = table.loc[names, column].astype(float)
        if not direct:
            power = power * table.loc[names, "efficiency"].astype(float)
        total += float(power.sum())
    return total


def _generation_twh(network, country: str, plant: str) -> float:
    total = 0.0
    for table_name, carrier, direct in COMPARISON_COMPONENTS[plant]:
        table = getattr(network, table_name)
        names = _matching(network, table, carrier, country)
        if len(names) == 0:
            continue
        if table_name == "links":
            energy = _dispatched(network, network.links_t.p0, names)
            if not direct and len(energy):
                energy = energy * table.loc[energy.index, "efficiency"].astype(float)
        elif table_name == "storage_units":
            dispatch = getattr(network.storage_units_t, "p_dispatch", None)
            if dispatch is None:
                continue
            energy = _dispatched(network, dispatch, names)
        else:
            energy = _dispatched(network, network.generators_t.p, names)
        total += float(energy.sum()) if len(energy) else 0.0
    return total * MWH_TO_TWH


def _annual_mwh(network, names: pd.Index) -> float:
    if len(names) == 0:
        return 0.0
    series = network.get_switchable_as_dense("Load", "p_set")[list(names)]
    weight = network.snapshot_weightings.objective
    return float(series.mul(weight, axis=0).sum().sum())


def _served_mwh(network, names: pd.Index) -> float:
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
    if len(generators):
        energy = _dispatched(network, network.generators_t.p, generators)
        if len(energy):
            shed = float(energy.clip(lower=0.0).sum())
    if bus_demand > 1e-6:
        shed *= demanded / bus_demand
    return demanded - shed


def _countries(network) -> list[str]:
    present = set(network.buses.country.dropna().astype(str).unique())
    return [country for country in present if country not in {"", "nan", "EU"}]


def _sector_loads(network, country: str, sector: str) -> pd.Index:
    carriers = network.loads.carrier.astype(str)
    in_country = network.loads.bus.map(network.buses.country).astype(str).eq(country)
    if sector == "industry":
        chosen = carriers.str.contains("industry", case=False) | carriers.eq("NH3")
    elif sector == "buildings":
        chosen = carriers.isin(BUILDING_LOADS)
    elif sector == "transport":
        chosen = carriers.str.startswith("land transport")
    elif sector == "aviation":
        chosen = carriers.isin(AVIATION_LOADS)
    elif sector == "maritime":
        chosen = carriers.str.startswith("shipping")
    else:
        chosen = pd.Series(False, index=network.loads.index)
    return network.loads.index[chosen & in_country]


def _carrier_sum(series: pd.Series | pd.DataFrame) -> pd.Series:
    if series is None or len(series) == 0:
        return pd.Series(dtype=float)
    if isinstance(series, pd.DataFrame):
        series = series.stack()
    if isinstance(series.index, pd.MultiIndex) and "carrier" in series.index.names:
        series = series.groupby(level="carrier").sum()
    return series


def _grouped(series: pd.Series | pd.DataFrame) -> dict[str, float]:
    values = _carrier_sum(series)
    totals = {}
    for label, names in COST_GROUPS.items():
        present = [name for name in names if name in values.index]
        totals[label] = float(values.loc[present].sum()) if present else 0.0
    return totals


def _fuel_twh(network, carriers: set[str]) -> float:
    names = network.generators.index[network.generators.carrier.astype(str).isin(carriers)]
    energy = _dispatched(network, network.generators_t.p, names)
    if len(energy) == 0:
        return 0.0
    return float(energy.sum()) * MWH_TO_TWH


def _store_gwh(network, carriers: set[str]) -> float:
    names = network.stores.index[network.stores.carrier.astype(str).isin(carriers)]
    if len(names) == 0:
        return 0.0
    column = "e_nom_opt" if "e_nom_opt" in network.stores.columns else "e_nom"
    return float(network.stores.loc[names, column].astype(float).sum()) / 1e3


def _technology_rows(network, year: int, step: str, reduction: float) -> list[dict]:
    rows = [
        _metric(year, step, reduction, "fossil", "Coal", "TWh", _fuel_twh(network, {"coal", "lignite"})),
        _metric(year, step, reduction, "fossil", "Gas", "TWh", _fuel_twh(network, {"gas"})),
        _metric(year, step, reduction, "fossil", "Oil", "TWh", _fuel_twh(network, {"oil", "oil primary"})),
    ]
    electrolysis = network.links.index[network.links.carrier.astype(str).eq("H2 Electrolysis")]
    column = "p_nom_opt" if "p_nom_opt" in network.links.columns else "p_nom"
    electrolyser_gw = float(network.links.loc[electrolysis, column].astype(float).sum()) / 1e3 if len(electrolysis) else 0.0
    rows.append(_metric(year, step, reduction, "electrolyser", "Electrolysis", "GW", electrolyser_gw))
    hydro = network.storage_units
    pumped = hydro.index[hydro.carrier.astype(str).eq("PHS")]
    pumped_gwh = 0.0
    if len(pumped) and "max_hours" in hydro.columns:
        power = hydro.loc[pumped, column].astype(float)
        pumped_gwh = float((power * hydro.loc[pumped, "max_hours"].astype(float)).sum()) / 1e3
    for label, gwh in (
        ("Battery", _store_gwh(network, {"battery", "home battery"})),
        ("Hydrogen", _store_gwh(network, {"H2 Store"})),
        ("Heat storage", _store_gwh(network, {
            "rural water tanks",
            "urban central water pits",
            "urban central water tanks",
            "urban decentral water tanks",
        })),
        ("Pumped hydro", pumped_gwh),
    ):
        rows.append(_metric(year, step, reduction, "storage", label, "GWh", gwh))
    for label, value in _grouped(network.statistics.capex()).items():
        rows.append(_metric(year, step, reduction, "investment", label, "M€/year", value / 1e6))
    for label, value in _grouped(network.statistics.opex()).items():
        rows.append(_metric(year, step, reduction, "operating", label, "M€/year", value / 1e6))
    return rows


def scenario_metrics(network, year: int, step: str, reduction: float) -> pd.DataFrame:
    """Capacity, generation, CO2 and sectoral final energy for one solved run."""
    countries = _countries(network)
    rows = []
    for plant, label in PLANT_LABELS.items():
        rows.append(_metric(year, step, reduction, "capacity", label, "GW", sum(_electric_mw(network, country, plant) for country in countries) / 1e3))
        rows.append(_metric(year, step, reduction, "generation", label, "TWh", sum(_generation_twh(network, country, plant) for country in countries)))
    for sector, label in CONSUMPTION_SECTORS:
        served_mwh = sum(_served_mwh(network, _sector_loads(network, country, sector)) for country in countries)
        rows.append(_metric(year, step, reduction, "consumption", label, "TWh", served_mwh * MWH_TO_TWH))
    rows.append(_metric(year, step, reduction, "emissions", "CO2", "Mt", annual_co2_tonnes(network) / 1e6))
    rows.extend(_technology_rows(network, year, step, reduction))
    return pd.DataFrame(rows)
