# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Capacity, cost and supply along the carbon-price ladder.

Values come from the solved network. Infinite potentials, such as a biomass
resource or a load-shedding generator, are left out.
"""

from __future__ import annotations

import math

import pandas as pd
import pypsa

from smac.accounts import annual_co2_tonnes, represented_years

CAPACITY_ORDER = (
    "Solar",
    "Onshore wind",
    "Offshore wind",
    "Nuclear",
    "Heat pumps",
    "Electric boilers",
    "Electrolysis",
    "BECCS",
    "Batteries",
    "Gas plants",
    "Coal",
)
SUPPLY_ORDER = (
    "Solar",
    "Onshore wind",
    "Offshore wind",
    "Nuclear",
    "Gas plants",
    "Coal",
    "Heat pumps",
    "Electric boilers",
    "Oil boilers",
    "Gas boilers",
)
COST_ORDER = (
    "Solar",
    "Onshore wind",
    "Offshore wind",
    "Nuclear",
    "Heat pumps",
    "Electric boilers",
    "Electrolysis",
    "BECCS",
    "Batteries",
    "Renovation",
    "Gas plants",
    "Gas boilers",
    "Oil",
    "Gas",
    "Coal",
    "Biomass",
    "Grid",
    "Other",
)


def group_name(carrier: str) -> str:
    """Map a network carrier onto a chart group."""
    name = str(carrier).lower()
    if "solar" in name:
        return "Solar"
    if "onshore" in name or name == "onwind":
        return "Onshore wind"
    if "offshore" in name or "offwind" in name:
        return "Offshore wind"
    if "nuclear" in name:
        return "Nuclear"
    if "heat pump" in name:
        return "Heat pumps"
    if "resistive" in name:
        return "Electric boilers"
    if "electrolys" in name:
        return "Electrolysis"
    if ("biomass" in name or "biogas" in name or "bioliquid" in name) and " cc" in name:
        return "BECCS"
    if "retrofit" in name:
        return "Renovation"
    if "battery" in name and "ev" not in name and "bev" not in name:
        return "Batteries"
    if "oil boiler" in name or name in {"oil", "oil primary"}:
        return "Oil"
    if "gas boiler" in name:
        return "Gas boilers"
    if name in {"ccgt", "ocgt", "combined-cycle gas", "open-cycle gas"} or "gas chp" in name:
        return "Gas plants"
    if name in {"coal", "lignite", "coal cc"} or name.startswith("coal"):
        return "Coal"
    if name == "gas" or name.startswith("gas "):
        return "Gas"
    if "biomass" in name or "biogas" in name or "bioliquid" in name:
        return "Biomass"
    if name in {"ac", "dc"} or "distribution grid" in name:
        return "Grid"
    if name == "dac" or name.startswith("dac"):
        return "DAC"
    return "Other"


def _finite(values: pd.Series) -> float:
    numeric = pd.to_numeric(values, errors="coerce")
    return float(numeric.where(numeric.abs() < 1e12).sum())


def _capacity_gw(table: pd.DataFrame, names: pd.Index, column: str) -> float:
    if len(names) == 0 or column not in table.columns:
        return 0.0
    return _finite(table.loc[names, column]) / 1e3


def _link_names(network: pypsa.Network, predicate) -> pd.Index:
    carriers = network.links.carrier.astype(str)
    return network.links.index[predicate(carriers)]


def capacity_gw(network: pypsa.Network) -> dict[str, float]:
    """Installed power in GW. Stores and unbounded resources are not included."""
    generators = network.generators
    links = network.links
    g_column = "p_nom_opt" if "p_nom_opt" in generators.columns else "p_nom"
    l_column = "p_nom_opt" if "p_nom_opt" in links.columns else "p_nom"
    g_carrier = generators.carrier.astype(str)
    found = {
        "Solar": _capacity_gw(generators, generators.index[g_carrier.isin(("solar", "solar rooftop", "solar-hsat"))], g_column),
        "Onshore wind": _capacity_gw(generators, generators.index[g_carrier.eq("onwind")], g_column),
        "Offshore wind": _capacity_gw(
            generators,
            generators.index[g_carrier.isin(("offwind-ac", "offwind-dc", "offwind-float"))],
            g_column,
        ),
        "Nuclear": _capacity_gw(generators, generators.index[g_carrier.eq("nuclear")], g_column),
        "Heat pumps": _capacity_gw(links, _link_names(network, lambda s: s.str.contains("heat pump", case=False)), l_column),
        "Electric boilers": _capacity_gw(links, _link_names(network, lambda s: s.str.contains("resistive", case=False)), l_column),
        "Electrolysis": _capacity_gw(links, _link_names(network, lambda s: s.eq("H2 Electrolysis")), l_column),
        "BECCS": _capacity_gw(
            links,
            _link_names(network, lambda s: s.str.contains("biomass|biogas|bioliquid", case=False) & s.str.contains(" cc", case=False)),
            l_column,
        ),
        "Batteries": _capacity_gw(
            links,
            _link_names(network, lambda s: s.str.contains("battery", case=False) & s.str.contains("charger", case=False) & ~s.str.contains("EV|BEV", case=False)),
            l_column,
        ),
        "Gas plants": _capacity_gw(
            links,
            _link_names(network, lambda s: s.isin(("CCGT", "OCGT", "CCGT CC")) | s.str.contains("gas CHP", case=False)),
            l_column,
        ),
        "Coal": _capacity_gw(links, _link_names(network, lambda s: s.isin(("coal", "coal CC", "lignite"))), l_column),
    }
    return {name: found[name] for name in CAPACITY_ORDER}


def _annual_mwh(network: pypsa.Network, flows: pd.DataFrame, names: pd.Index, outgoing: bool) -> float:
    if flows is None or flows.empty or len(names) == 0:
        return 0.0
    present = [name for name in names if name in flows.columns]
    if not present:
        return 0.0
    years = represented_years(network)
    if years <= 0.0:
        return 0.0
    weight = network.snapshot_weightings["objective"]
    total = float(flows[present].mul(weight, axis=0).sum().sum())
    if outgoing:
        total = -total
    if not math.isfinite(total):
        return 0.0
    return max(total, 0.0) / years


def supply_twh(network: pypsa.Network) -> dict[str, float]:
    """Annual electricity or heat in TWh."""
    generators = network.generators
    g_carrier = generators.carrier.astype(str)
    generated = network.generators_t.p

    def from_generators(carriers: tuple[str, ...]) -> float:
        return _annual_mwh(network, generated, generators.index[g_carrier.isin(carriers)], outgoing=False) / 1e6

    def from_links(names: pd.Index, port: str, outgoing: bool) -> float:
        flows = getattr(network.links_t, port, None)
        return _annual_mwh(network, flows, names, outgoing) / 1e6

    return {
        "Solar": from_generators(("solar", "solar rooftop", "solar-hsat")),
        "Onshore wind": from_generators(("onwind",)),
        "Offshore wind": from_generators(("offwind-ac", "offwind-dc", "offwind-float")),
        "Nuclear": from_generators(("nuclear",)),
        "Gas plants": from_links(_link_names(network, lambda s: s.isin(("CCGT", "OCGT", "CCGT CC")) | s.str.contains("gas CHP", case=False)), "p1", True),
        "Coal": from_links(_link_names(network, lambda s: s.isin(("coal", "coal CC", "lignite"))), "p1", True),
        "Heat pumps": from_links(_link_names(network, lambda s: s.str.contains("heat pump", case=False)), "p0", True),
        "Electric boilers": from_links(_link_names(network, lambda s: s.str.contains("resistive", case=False)), "p1", True),
        "Oil boilers": from_links(_link_names(network, lambda s: s.str.contains("oil boiler", case=False)), "p1", True),
        "Gas boilers": from_links(_link_names(network, lambda s: s.str.contains("gas boiler", case=False)), "p1", True),
    }


def _grouped_cost_bn(network: pypsa.Network, kind: str) -> dict[str, float]:
    series = network.statistics.capex() if kind == "capital" else network.statistics.opex()
    if isinstance(series, pd.DataFrame):
        series = series.stack()
    if isinstance(series.index, pd.MultiIndex) and "carrier" in series.index.names:
        series = series.groupby(level="carrier").sum()
    totals = {name: 0.0 for name in COST_ORDER}
    for carrier, value in series.items():
        number = float(value)
        if not math.isfinite(number):
            continue
        group = group_name(str(carrier))
        if group not in totals:
            group = "Other"
        totals[group] += number / 1e9
    return totals


def cost_bn(network: pypsa.Network, price: float) -> dict[str, float]:
    """Annual capital, operating cost and the carbon payment, in billion EUR."""
    capital = _grouped_cost_bn(network, "capital")
    operating = _grouped_cost_bn(network, "operating")
    payment = float(price) * annual_co2_tonnes(network) / 1e9
    return {"capital": capital, "operating": operating, "carbon_payment_bn": payment}
