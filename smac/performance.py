# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Roll a solved network back to 2025 technology efficiencies or today's industry ratios.

Both switches happen when the scenario is solved. The prepared network already
carries the planning-year cost file and that year's industry ratios. Removing
efficiency replaces technical conversion values with the 2025 cost file and
leaves investment costs on the planning year. Removing industrial efficiency
scales industry loads from the horizon ratios back to a future fraction of zero.
Heat-pump performance stays on its hourly temperature profile.
"""

from __future__ import annotations

import logging
import tempfile
from pathlib import Path

import pandas as pd

from smac.common import ROOT, TECHNOLOGY_DATA_VERSION

logger = logging.getLogger(__name__)

REFERENCE_YEAR = 2025
# prepare_sector_network converts coke demand into coal-equivalent energy.
_COKE_TO_COAL = 1.366

# Carrier fragment, cost-file technology, and which stored costs move with efficiency.
# A cost name of None is resolved from the carrier. Capital and marginal costs are
# scaled only where the network stores them already multiplied by efficiency.
_RULES: tuple[tuple[str, str | None, bool, bool, bool], ...] = (
    ("H2 Electrolysis", "electrolysis", False, False, False),
    ("H2 Fuel Cell", "fuel cell", True, False, False),
    ("H2 turbine", "OCGT", True, True, False),
    ("Fischer-Tropsch", "Fischer-Tropsch", True, True, True),
    ("Sabatier", "methanation", True, False, True),
    ("biomass to liquid", "BtL", True, True, False),
    ("biomass boiler", "biomass boiler", True, False, False),
    ("gas boiler", None, True, False, False),
    ("oil boiler", "decentral oil boiler", True, False, False),
    ("solid biomass CHP CC", "central solid biomass CHP CC", False, False, False),
    ("solid biomass CHP", "central solid biomass CHP", False, False, False),
)

_LOAD_COLUMNS = {
    "solid biomass for industry": "solid biomass",
    "gas for industry": "methane",
    "H2 for industry": "hydrogen",
    "industry methanol": "methanol",
    "naphtha for industry": "naphtha",
    "low-temperature heat for industry": "low-temperature heat",
    "industry electricity": "electricity",
    "process emissions": "process emission",
    "NH3": "ammonia",
}


def read_cost_parameters(year: int) -> pd.DataFrame:
    """Technical parameters from the technology-data archive for one year."""
    path = ROOT / "data" / "costs" / "archive" / TECHNOLOGY_DATA_VERSION / f"costs_{year}.csv"
    if not path.exists():
        raise FileNotFoundError(f"Missing cost file {path}.")
    raw = pd.read_csv(path)
    return raw.pivot_table(index="technology", columns="parameter", values="value", aggfunc="first")


def apply_reference_efficiencies(
    network,
    planning_year: int,
    planning: pd.DataFrame | None = None,
    reference: pd.DataFrame | None = None,
) -> int:
    """Put 2025 conversion values on components that use the planning-year cost file."""
    planning = read_cost_parameters(planning_year) if planning is None else planning
    reference = read_cost_parameters(REFERENCE_YEAR) if reference is None else reference
    changed = 0
    changed += _retune_links(network, planning, reference)
    changed += _retune_generators(network, planning, reference)
    changed += _retune_batteries(network, planning, reference)
    logger.info(
        "Set %s components to %s efficiencies. Capital costs stay on %s.",
        changed,
        REFERENCE_YEAR,
        planning_year,
    )
    return changed


def apply_industry_baseline(network, planning_year: int, resource_dir: Path) -> int:
    """Scale industry loads from the horizon ratios to today's ratios."""
    horizon, today = industry_demands(Path(resource_dir), int(planning_year))
    changed = apply_industry_demands(network, horizon, today)
    logger.info("Scaled %s industry loads to today's sector ratios.", changed)
    return changed


def apply_industry_demands(network, horizon: pd.DataFrame, today: pd.DataFrame) -> int:
    """Scale each industry load by today's demand divided by the horizon demand."""
    loads = getattr(network, "loads", None)
    if loads is None or len(loads) == 0 or "carrier" not in loads.columns:
        return 0
    changed = 0
    for name, carrier in loads["carrier"].astype(str).items():
        factor = _industry_factor(str(name), carrier, horizon, today)
        if factor is None or abs(factor - 1.0) <= 1e-9:
            continue
        _scale_load(network, name, factor)
        changed += 1
    feedstock = _feedstock_factor(horizon, today)
    if feedstock is not None and abs(feedstock - 1.0) > 1e-9:
        links = getattr(network, "links", None)
        if links is not None and len(links) and "carrier" in links.columns and "efficiency2" in links.columns:
            chosen = links.index[links["carrier"].astype(str).eq("naphtha for industry")]
            links.loc[chosen, "efficiency2"] = links.loc[chosen, "efficiency2"].astype(float) * feedstock
            changed += len(chosen)
    return changed


def industry_demands(resource_dir: Path, year: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Horizon demand already used to build the network, and the same demand at fraction 0."""
    horizon = pd.read_csv(_require(resource_dir, f"industrial_energy_demand_{year}.csv"), index_col=0)
    ratios_path = Path(tempfile.mkdtemp(prefix="smac-industry-")) / "ratios.csv"
    from scripts.build_industry_sector_ratios_intermediate import (
        build_industry_sector_ratios_intermediate,
    )

    build_industry_sector_ratios_intermediate(
        str(_require(resource_dir, "industrial_energy_demand_per_country_today.csv")),
        str(_require(resource_dir, "industrial_production_per_country.csv")),
        str(_require(resource_dir, "industry_sector_ratios.csv")),
        str(ratios_path),
        0.0,
    )
    ratios = pd.read_csv(ratios_path, header=[0, 1], index_col=0)
    production = pd.read_csv(_require(resource_dir, f"industrial_production_{year}.csv"), index_col=0)
    today = _nodal_demand(ratios, production)
    return horizon, today


def _nodal_demand(sector_ratios: pd.DataFrame, production_tonnes: pd.DataFrame) -> pd.DataFrame:
    """Same aggregation as ``build_industrial_energy_demand_per_node``."""
    nodal_production = production_tonnes / 1e3
    by_node = pd.concat({node: sector_ratios[node[:2]] for node in nodal_production.index}, axis=1)
    stacked = nodal_production.stack()
    stacked.index.names = [None, None]
    nodal = by_node.multiply(stacked).T.groupby(level=0).sum()
    return nodal.rename(columns={"elec": "electricity", "biomass": "solid biomass", "heat": "low-temperature heat"})


def _retune_links(network, planning: pd.DataFrame, reference: pd.DataFrame) -> int:
    links = getattr(network, "links", None)
    if links is None or len(links) == 0 or "carrier" not in links.columns or "efficiency" not in links.columns:
        return 0
    changed = 0
    for name, carrier in links["carrier"].astype(str).items():
        if "heat pump" in carrier.casefold():
            continue
        rule = _match_rule(carrier)
        if rule is None:
            continue
        _fragment, cost_name, scale_capital, scale_marginal, scale_secondary = rule
        cost_name = _cost_name(carrier, cost_name)
        if cost_name not in planning.index or cost_name not in reference.index:
            continue
        if "efficiency" not in planning.columns:
            continue
        current = float(planning.at[cost_name, "efficiency"])
        updated = float(reference.at[cost_name, "efficiency"])
        if not _close(links.at[name, "efficiency"], current) or _close(current, updated):
            continue
        ratio = updated / current
        links.at[name, "efficiency"] = updated
        if scale_capital and "capital_cost" in links.columns:
            links.at[name, "capital_cost"] = float(links.at[name, "capital_cost"]) * ratio
        if scale_marginal and "marginal_cost" in links.columns:
            links.at[name, "marginal_cost"] = float(links.at[name, "marginal_cost"]) * ratio
        if scale_secondary and "efficiency2" in links.columns:
            links.at[name, "efficiency2"] = float(links.at[name, "efficiency2"]) * ratio
        changed += 1
    return changed


def _retune_generators(network, planning: pd.DataFrame, reference: pd.DataFrame) -> int:
    generators = getattr(network, "generators", None)
    if generators is None or len(generators) == 0 or "efficiency" not in generators.columns:
        return 0
    changed = 0
    for name, carrier in generators["carrier"].astype(str).items():
        if carrier not in planning.index or carrier not in reference.index:
            continue
        if "efficiency" not in planning.columns:
            continue
        current = float(planning.at[carrier, "efficiency"])
        updated = float(reference.at[carrier, "efficiency"])
        if not _close(generators.at[name, "efficiency"], current) or _close(current, updated):
            continue
        generators.at[name, "efficiency"] = updated
        if "marginal_cost" in generators.columns and "VOM" in planning.columns:
            vom = float(planning.at[carrier, "VOM"])
            fuel_component = float(generators.at[name, "marginal_cost"]) - vom
            generators.at[name, "marginal_cost"] = vom + fuel_component * (current / updated)
        changed += 1
    return changed


def _retune_batteries(network, planning: pd.DataFrame, reference: pd.DataFrame) -> int:
    if "battery inverter" not in planning.index or "battery inverter" not in reference.index:
        return 0
    current = float(planning.at["battery inverter", "efficiency"])
    updated = float(reference.at["battery inverter", "efficiency"])
    if _close(current, updated):
        return 0
    stores = getattr(network, "storage_units", None)
    if stores is None or len(stores) == 0 or "carrier" not in stores.columns:
        return 0
    changed = 0
    old_leg = current ** 0.5
    new_leg = updated ** 0.5
    batteries = stores.index[stores["carrier"].astype(str).isin(("battery", "home battery"))]
    for name in batteries:
        store_ok = "efficiency_store" in stores.columns and _close(stores.at[name, "efficiency_store"], old_leg)
        dispatch_ok = "efficiency_dispatch" in stores.columns and _close(stores.at[name, "efficiency_dispatch"], old_leg)
        if not store_ok and not dispatch_ok:
            continue
        if store_ok:
            stores.at[name, "efficiency_store"] = new_leg
        if dispatch_ok:
            stores.at[name, "efficiency_dispatch"] = new_leg
        changed += 1
    return changed


def _match_rule(carrier: str):
    for rule in _RULES:
        if rule[0] in carrier:
            return rule
    return None


def _cost_name(carrier: str, cost_name: str | None) -> str:
    if cost_name is not None:
        return cost_name
    if "gas boiler" in carrier:
        if "urban central" in carrier:
            return "central gas boiler"
        return "decentral gas boiler"
    raise ValueError(f"No cost technology for carrier {carrier!r}.")


def _industry_factor(load_name: str, carrier: str, horizon: pd.DataFrame, today: pd.DataFrame) -> float | None:
    if carrier == "coal for industry":
        if not {"coal", "coke"}.issubset(horizon.columns) or not {"coal", "coke"}.issubset(today.columns):
            return None
        return _column_factor(load_name, carrier, horizon, today, column=None)
    column = _LOAD_COLUMNS.get(carrier)
    if column is None or column not in horizon.columns or column not in today.columns:
        return None
    return _column_factor(load_name, carrier, horizon, today, column=column)


def _column_factor(
    load_name: str,
    carrier: str,
    horizon: pd.DataFrame,
    today: pd.DataFrame,
    column: str | None,
) -> float | None:
    node = _node_of(load_name, carrier)
    if node in horizon.index and node in today.index:
        base = _energy(horizon, node, column)
        revised = _energy(today, node, column)
    else:
        base = _energy(horizon, None, column)
        revised = _energy(today, None, column)
    if base == 0.0:
        return None
    return revised / base


def _energy(frame: pd.DataFrame, node: str | None, column: str | None) -> float:
    rows = frame if node is None else frame.loc[[node]]
    if column is None:
        return float(rows["coal"].sum() + _COKE_TO_COAL * rows["coke"].sum())
    return float(rows[column].sum())


def _feedstock_factor(horizon: pd.DataFrame, today: pd.DataFrame) -> float | None:
    needed = {"naphtha", "process emission from feedstock"}
    if not needed.issubset(horizon.columns) or not needed.issubset(today.columns):
        return None

    def ratio(frame: pd.DataFrame) -> float | None:
        naphtha = float(frame["naphtha"].sum())
        if naphtha == 0.0:
            return None
        return float(frame["process emission from feedstock"].sum()) / naphtha

    base = ratio(horizon)
    revised = ratio(today)
    if base in {None, 0.0} or revised is None:
        return None
    return revised / base


def _scale_load(network, name: str, factor: float) -> None:
    if "p_set" in network.loads.columns:
        network.loads.at[name, "p_set"] = float(network.loads.at[name, "p_set"]) * factor
    series = getattr(network, "loads_t", None)
    if series is not None and name in series.p_set.columns:
        series.p_set[name] = series.p_set[name] * factor


def _node_of(load_name: str, carrier: str) -> str:
    suffix = f" {carrier}"
    if load_name.endswith(suffix):
        return load_name[: -len(suffix)]
    return load_name


def _require(resource_dir: Path, name: str) -> Path:
    directory = Path(resource_dir)
    for folder in [directory, *directory.parents]:
        candidate = folder / name
        if candidate.exists():
            return candidate
        if folder == ROOT:
            break
    raise FileNotFoundError(
        f"Missing {name} under {directory}. Industrial efficiency is applied when the scenario is solved, "
        "and it needs the industry demand files from that run."
    )


def _close(value, target: float) -> bool:
    if pd.isna(value) or pd.isna(target):
        return False
    value = float(value)
    target = float(target)
    return abs(value - target) <= max(1e-4, 1e-3 * abs(target))
