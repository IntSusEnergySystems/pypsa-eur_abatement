# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Roll technology efficiencies back to 2025, or industry demand back to today's ratios.

Both switches happen when the scenario is solved. The prepared network already
carries the planning-year cost file and that year's industry ratios. Removing
efficiency puts 2025 conversion values on every efficiency port built from the
cost file. Investment costs stay on the planning year. A cost that was stored
already multiplied by a conversion value is rescaled with the 2025 value.
Heat pumps keep their hourly temperature profile. Solar, onshore wind and
offshore wind keep the weather profile from the renewable-profile build.
Removing industrial efficiency scales industry loads from the horizon ratios
back to a future fraction of zero.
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

# Weather-driven technologies. Their output is a capacity-factor profile, not a
# cost-file conversion that this switch can roll back.
_RENEWABLE_GENERATORS = {
    "solar",
    "solar rooftop",
    "solar-hsat",
    "onwind",
    "offwind-ac",
    "offwind-dc",
    "offwind-float",
}

# Shares of waste heat connected to district heating in the sector config, and the
# fixed remainder used by prepare_sector_network before that share is applied.
_WASTE_HEAT = {
    "H2 Electrolysis": ("efficiency2", 0.84, 0.25),
    "H2 Fuel Cell": ("efficiency2", 0.95, 1.0),
    "Fischer-Tropsch": ("efficiency3", 0.95, 0.25),
    "Sabatier": ("efficiency3", 0.95, 0.25),
}
_CC_CAPITAL_FACTOR = {"gas": 2.0, "biomass": 1.1, "coal": 1.1, "cement": 1.0}
_SMR_CAPTURE_FRACTION = 0.9
_DISCOUNT_RATE = 0.07
_LIFETIME = 25.0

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
    """Technical parameters from the technology-data archive for one year.

    Investments quoted per kW are converted to per MW, as in the cost preparation
    used to build the network.
    """
    path = ROOT / "data" / "costs" / "archive" / TECHNOLOGY_DATA_VERSION / f"costs_{year}.csv"
    if not path.exists():
        raise FileNotFoundError(f"Missing cost file {path}.")
    raw = pd.read_csv(path)
    if "unit" in raw.columns:
        per_kw = raw["unit"].astype(str).str.contains("/kW", na=False)
        raw.loc[per_kw, "value"] = raw.loc[per_kw, "value"] * 1000.0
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
        before = _conversion(carrier, planning, planning)
        after = _conversion(carrier, reference, planning)
        if before is None or after is None:
            continue
        if not _close(links.at[name, "efficiency"], before["efficiency"]):
            continue
        touched = _write_port(links, name, "efficiency", after["efficiency"])
        for column in ("efficiency2", "efficiency3", "efficiency4"):
            if column not in before or column not in links.columns:
                continue
            if _close(links.at[name, column], before[column]):
                touched = _write_port(links, name, column, after[column]) or touched
        touched = _write_cost(links, name, "capital_cost", before, after) or touched
        touched = _write_cost(links, name, "marginal_cost", before, after) or touched
        if touched:
            changed += 1
    return changed


def _retune_generators(network, planning: pd.DataFrame, reference: pd.DataFrame) -> int:
    generators = getattr(network, "generators", None)
    if generators is None or len(generators) == 0 or "efficiency" not in generators.columns:
        return 0
    changed = 0
    for name, carrier in generators["carrier"].astype(str).items():
        if carrier in _RENEWABLE_GENERATORS or carrier.startswith("offwind"):
            continue
        current = _get(planning, carrier, "efficiency")
        updated = _get(reference, carrier, "efficiency")
        if current is None or updated is None:
            continue
        if not _close(generators.at[name, "efficiency"], current) or _close(current, updated):
            continue
        generators.at[name, "efficiency"] = updated
        if "marginal_cost" in generators.columns and _get(planning, carrier, "VOM") is not None:
            vom = _get(planning, carrier, "VOM")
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


def _conversion(carrier: str, technical: pd.DataFrame, money: pd.DataFrame) -> dict | None:
    """Efficiency ports of one link, using ``technical`` conversions and ``money`` costs.

    ``money`` is the planning-year table, so investment and fuel CO2 stay there.
    A returned ``capital`` or ``marginal`` is the absolute annual cost. A
    ``capital_factor`` means the stored cost is that factor times a planning-year
    cost, and the network value is rescaled by the ratio of the two factors.
    """
    built = _ports(carrier, technical, money)
    if built is None:
        return None
    waste = _WASTE_HEAT.get(carrier)
    if waste is not None and "efficiency" in built:
        column, base, share = waste
        built[column] = (base - built["efficiency"]) * share
    return built


def _ports(carrier: str, technical: pd.DataFrame, money: pd.DataFrame) -> dict | None:
    if carrier == "H2 Electrolysis":
        efficiency = _get(technical, "electrolysis", "efficiency")
        return None if efficiency is None else {"efficiency": efficiency}
    if carrier == "H2 Fuel Cell":
        efficiency = _get(technical, "fuel cell", "efficiency")
        return None if efficiency is None else {"efficiency": efficiency, "capital_factor": efficiency}
    if carrier == "H2 turbine":
        efficiency = _get(technical, "OCGT", "efficiency")
        if efficiency is None:
            return None
        return {"efficiency": efficiency, "capital_factor": efficiency, "marginal_factor": efficiency}
    if carrier == "Fischer-Tropsch":
        efficiency = _get(technical, "Fischer-Tropsch", "efficiency")
        co2 = _get(money, "oil", "CO2 intensity")
        if efficiency is None or co2 is None:
            return None
        return {
            "efficiency": efficiency,
            "efficiency2": -co2 * efficiency,
            "capital_factor": efficiency,
            "marginal_factor": efficiency,
        }
    if carrier == "Sabatier":
        efficiency = _get(technical, "methanation", "efficiency")
        co2 = _get(money, "gas", "CO2 intensity")
        if efficiency is None or co2 is None:
            return None
        return {
            "efficiency": efficiency,
            "efficiency2": -efficiency * co2,
            "capital_factor": efficiency,
        }
    if carrier == "biomass to liquid":
        efficiency = _get(technical, "BtL", "efficiency")
        stored = _get(technical, "BtL", "CO2 stored")
        co2 = _get(money, "solid biomass", "CO2 intensity")
        if efficiency is None or stored is None or co2 is None:
            return None
        return {"efficiency": efficiency, "efficiency2": -co2 + stored, "capital_factor": efficiency, "marginal_factor": efficiency}
    if carrier == "biomass to liquid CC":
        return _biomass_to_liquid_cc(technical, money)
    if carrier == "electrobiofuels":
        return _electrobiofuels(technical, money)
    if carrier == "DAC":
        return _dac(technical)
    if carrier in {"battery charger", "battery discharger", "home battery charger", "home battery discharger"}:
        efficiency = _get(technical, "battery inverter", "efficiency")
        return None if efficiency is None else {"efficiency": efficiency ** 0.5}
    if carrier == "CCGT":
        return _power_plant(technical, money, "CCGT", "gas", capture=False)
    if carrier == "CCGT CC":
        return _power_plant(technical, money, "CCGT", "gas", capture=True, capture_name="cement capture", c_v_name="CCGT")
    if carrier == "OCGT":
        return _power_plant(technical, money, "OCGT", "gas", capture=False)
    if carrier == "coal":
        return _power_plant(technical, money, "coal", "coal", capture=False)
    if carrier == "coal CC":
        return _power_plant(
            technical, money, "coal", "coal", capture=True, capture_name="cement capture", c_v_name="central coal CHP"
        )
    if carrier == "oil":
        return _power_plant(technical, money, "oil", "oil", capture=False)
    if carrier == "urban central gas CHP":
        return _gas_chp(technical, money, capture=False)
    if carrier == "urban central gas CHP CC":
        return _gas_chp(technical, money, capture=True)
    if "solid biomass CHP CC" in carrier:
        return _biomass_chp(technical, money, capture=True)
    if "solid biomass CHP" in carrier:
        return _biomass_chp(technical, money, capture=False)
    if "biomass boiler" in carrier and "CHP" not in carrier:
        efficiency = _get(technical, "biomass boiler", "efficiency")
        return None if efficiency is None else {"efficiency": efficiency, "capital_factor": efficiency}
    if "gas boiler" in carrier and "CHP" not in carrier and "steam" not in carrier:
        name = "central gas boiler" if "urban central" in carrier else "decentral gas boiler"
        efficiency = _get(technical, name, "efficiency")
        co2 = _get(money, "gas", "CO2 intensity")
        if efficiency is None:
            return None
        ports = {"efficiency": efficiency, "capital_factor": efficiency}
        if co2 is not None:
            ports["efficiency2"] = co2
        return ports
    if "oil boiler" in carrier:
        efficiency = _get(technical, "decentral oil boiler", "efficiency")
        co2 = _get(money, "oil", "CO2 intensity")
        if efficiency is None:
            return None
        ports = {"efficiency": efficiency, "capital_factor": efficiency}
        if co2 is not None:
            ports["efficiency2"] = co2
        return ports
    if "resistive heater" in carrier:
        name = "central resistive heater" if "urban central" in carrier else "decentral resistive heater"
        efficiency = _get(technical, name, "efficiency")
        return None if efficiency is None else {"efficiency": efficiency, "capital_factor": efficiency}
    if carrier == "SMR":
        efficiency = _get(technical, "SMR", "efficiency")
        co2 = _get(money, "gas", "CO2 intensity")
        if efficiency is None:
            return None
        ports = {"efficiency": efficiency}
        if co2 is not None:
            ports["efficiency2"] = co2
        return ports
    if carrier == "SMR CC":
        efficiency = _get(technical, "SMR CC", "efficiency")
        co2 = _get(money, "gas", "CO2 intensity")
        if efficiency is None or co2 is None:
            return None
        return {
            "efficiency": efficiency,
            "efficiency2": co2 * (1.0 - _SMR_CAPTURE_FRACTION),
            "efficiency3": co2 * _SMR_CAPTURE_FRACTION,
        }
    if carrier == "biogas to gas":
        efficiency = _get(technical, "biogas", "efficiency")
        co2 = _get(money, "gas", "CO2 intensity")
        if efficiency is None:
            return None
        ports = {"efficiency": efficiency}
        if co2 is not None:
            ports["efficiency2"] = -co2
        return ports
    if carrier == "gas for industry CC":
        return _industry_capture(technical, money, "gas", _CC_CAPITAL_FACTOR["gas"])
    if carrier == "solid biomass for industry CC":
        return _industry_capture(technical, money, "solid biomass", _CC_CAPITAL_FACTOR["biomass"])
    if carrier == "process emissions CC":
        return _process_capture(technical)
    if carrier == "methanolisation":
        return _methanolisation(technical, money)
    if carrier == "Haber-Bosch":
        return _haber_bosch(technical)
    return None


def _power_plant(
    technical: pd.DataFrame,
    money: pd.DataFrame,
    plant: str,
    fuel: str,
    capture: bool,
    capture_name: str = "cement capture",
    c_v_name: str | None = None,
) -> dict | None:
    efficiency = _get(technical, plant, "efficiency")
    co2 = _get(money, fuel, "CO2 intensity")
    if efficiency is None:
        return None
    if not capture:
        ports = {"efficiency": efficiency, "capital_factor": efficiency, "marginal_factor": efficiency}
        if co2 is not None:
            ports["efficiency2"] = co2
        return ports
    if co2 is None:
        return None
    loss = _capture_loss(technical, co2, capture_name, _get(technical, c_v_name or plant, "c_v"))
    rate = _get(technical, capture_name, "capture_rate")
    if loss is None or rate is None:
        return None
    ports = {
        "efficiency": efficiency - loss,
        "efficiency2": co2 * (1.0 - rate),
        "efficiency3": co2 * rate,
        "marginal_factor": efficiency,
    }
    plant_capital = _annual_capital(money, plant)
    capture_capital = _annual_capital(money, capture_name)
    factor = _CC_CAPITAL_FACTOR["coal" if plant == "coal" else "gas"]
    if plant_capital is not None and capture_capital is not None:
        ports["capital"] = plant_capital * efficiency + capture_capital * factor * co2
    return ports


def _gas_chp(technical: pd.DataFrame, money: pd.DataFrame, capture: bool) -> dict | None:
    efficiency = _get(technical, "central gas CHP", "efficiency")
    slope = _get(technical, "central gas CHP", "c_b")
    co2 = _get(money, "gas", "CO2 intensity")
    if efficiency is None or slope in {None, 0.0} or co2 is None:
        return None
    heat = efficiency / slope
    if not capture:
        return {
            "efficiency": efficiency,
            "efficiency2": heat,
            "efficiency3": co2,
            "capital_factor": efficiency,
            "marginal_factor": efficiency,
        }
    electricity = _capture_electricity(technical, "biomass CHP capture")
    rate = _get(technical, "biomass CHP capture", "capture_rate")
    heat_credit = _capture_heat_credit(technical, "biomass CHP capture")
    if electricity is None or rate is None or heat_credit is None:
        return None
    ports = {
        "efficiency": efficiency - co2 * electricity,
        "efficiency2": heat + co2 * heat_credit,
        "efficiency3": co2 * (1.0 - rate),
        "efficiency4": co2 * rate,
        "marginal_factor": efficiency,
    }
    plant_capital = _annual_capital(money, "central gas CHP")
    capture_capital = _annual_capital(money, "biomass CHP capture")
    if plant_capital is not None and capture_capital is not None:
        ports["capital"] = plant_capital * efficiency + capture_capital * co2
    return ports


def _biomass_chp(technical: pd.DataFrame, money: pd.DataFrame, capture: bool) -> dict | None:
    name = "central solid biomass CHP CC" if capture else "central solid biomass CHP"
    efficiency = _get(technical, name, "efficiency")
    heat = _get(technical, name, "efficiency-heat")
    co2 = _get(money, "solid biomass", "CO2 intensity")
    if efficiency is None or heat is None:
        return None
    if not capture:
        return {
            "efficiency": efficiency,
            "efficiency2": heat,
            "capital_factor": efficiency,
            "marginal_factor": efficiency,
        }
    if co2 is None:
        return None
    electricity = _capture_electricity(technical, "biomass CHP capture")
    rate = _get(technical, "biomass CHP capture", "capture_rate")
    if electricity is None or rate is None:
        return None
    ports = {
        "efficiency": efficiency - co2 * electricity,
        "efficiency2": heat,
        "efficiency3": -co2 * rate,
        "efficiency4": co2 * rate,
        "marginal_factor": efficiency,
    }
    plant_capital = _annual_capital(money, name)
    capture_capital = _annual_capital(money, "biomass CHP capture")
    if plant_capital is not None and capture_capital is not None:
        ports["capital"] = plant_capital * efficiency + capture_capital * co2
    return ports


def _biomass_to_liquid_cc(technical: pd.DataFrame, money: pd.DataFrame) -> dict | None:
    efficiency = _get(technical, "BtL", "efficiency")
    stored = _get(technical, "BtL", "CO2 stored")
    rate = _get(technical, "BtL", "capture rate")
    co2 = _get(money, "solid biomass", "CO2 intensity")
    if None in {efficiency, stored, rate, co2}:
        return None
    ports = {
        "efficiency": efficiency,
        "efficiency2": -co2 + stored * (1.0 - rate),
        "efficiency3": stored * rate,
        "marginal_factor": efficiency,
    }
    plant_capital = _annual_capital(money, "BtL")
    capture_capital = _annual_capital(money, "biomass CHP capture")
    if plant_capital is not None and capture_capital is not None:
        ports["capital"] = plant_capital * efficiency + capture_capital * stored
    return ports


def _electrobiofuels(technical: pd.DataFrame, money: pd.DataFrame) -> dict | None:
    biomass = _get(technical, "electrobiofuels", "efficiency-biomass")
    hydrogen = _get(technical, "electrobiofuels", "efficiency-hydrogen")
    stored = _get(technical, "BtL", "CO2 stored")
    rate = _get(technical, "Fischer-Tropsch", "capture rate")
    carbon = _get(technical, "BtL", "C stored")
    co2 = _get(money, "solid biomass", "CO2 intensity")
    if None in {biomass, hydrogen, stored, rate, co2} or hydrogen == 0.0:
        return None
    ports = {
        "efficiency": biomass,
        "efficiency2": -biomass / hydrogen,
        "efficiency3": -co2 + stored * (1.0 - rate),
    }
    btl_capital = _annual_capital(money, "BtL")
    ft_capital = _annual_capital(money, "Fischer-Tropsch")
    btl_efficiency = _get(technical, "BtL", "efficiency")
    ft_efficiency = _get(technical, "Fischer-Tropsch", "efficiency")
    if None not in {btl_capital, ft_capital, carbon, btl_efficiency, ft_efficiency}:
        ports["capital"] = btl_capital * btl_efficiency + carbon * ft_capital * ft_efficiency
    btl_vom = _get(money, "BtL", "VOM")
    ft_vom = _get(money, "Fischer-Tropsch", "VOM")
    if None not in {btl_vom, ft_vom, carbon, btl_efficiency, ft_efficiency}:
        ports["marginal"] = btl_vom * btl_efficiency + carbon * ft_vom * ft_efficiency
    return ports


def _dac(technical: pd.DataFrame) -> dict | None:
    electricity = _sum_inputs(technical, "direct air capture", ("electricity-input", "compression-electricity-input"))
    heat = _get(technical, "direct air capture", "heat-input")
    heat_credit = _get(technical, "direct air capture", "compression-heat-output")
    if electricity in {None, 0.0} or heat is None or heat_credit is None:
        return None
    heat_need = heat - heat_credit
    return {"efficiency": -heat_need / electricity, "efficiency2": -1.0 / electricity, "efficiency3": 1.0 / electricity}


def _industry_capture(technical: pd.DataFrame, money: pd.DataFrame, fuel: str, factor: float) -> dict | None:
    co2 = _get(money, fuel, "CO2 intensity")
    rate = _get(technical, "cement capture", "capture_rate")
    electricity = _capture_electricity(technical, "cement capture")
    if co2 is None or rate is None or electricity is None:
        return None
    if fuel == "solid biomass":
        removed = -co2 * rate
        captured = co2 * rate
    else:
        removed = co2 * (1.0 - rate)
        captured = co2 * rate
    ports = {
        "efficiency": 0.9,
        "efficiency2": removed,
        "efficiency3": captured,
        "efficiency4": -co2 * electricity,
    }
    capture_capital = _annual_capital(money, "cement capture")
    if capture_capital is not None:
        ports["capital"] = capture_capital * co2 * factor
    return ports


def _process_capture(technical: pd.DataFrame) -> dict | None:
    rate = _get(technical, "cement capture", "capture_rate")
    electricity = _capture_electricity(technical, "cement capture")
    if rate is None or electricity is None:
        return None
    return {"efficiency": 1.0 - rate, "efficiency2": rate, "efficiency3": -electricity}


def _methanolisation(technical: pd.DataFrame, money: pd.DataFrame) -> dict | None:
    hydrogen = _get(technical, "methanolisation", "hydrogen-input")
    if hydrogen in {None, 0.0}:
        return None
    electricity = _get(technical, "methanolisation", "electricity-input")
    carbon = _get(technical, "methanolisation", "carbondioxide-input")
    heat = _get(technical, "methanolisation", "heat-output")
    if None in {electricity, carbon, heat}:
        return None
    return {
        "efficiency": 1.0 / hydrogen,
        "efficiency2": -electricity / hydrogen,
        "efficiency3": -carbon / hydrogen,
        "efficiency4": heat / hydrogen * 0.25,
    }


def _haber_bosch(technical: pd.DataFrame) -> dict | None:
    electricity = _get(technical, "Haber-Bosch", "electricity-input")
    hydrogen = _get(technical, "Haber-Bosch", "hydrogen-input")
    if electricity in {None, 0.0} or hydrogen is None:
        return None
    return {"efficiency": 1.0 / electricity, "efficiency2": -hydrogen / electricity}


def _capture_loss(technical: pd.DataFrame, co2: float, capture: str, c_v: float | None) -> float | None:
    if c_v is None:
        return None
    rate = _get(technical, capture, "capture_rate")
    electricity = _capture_electricity(technical, capture)
    heat = _get(technical, capture, "heat-input")
    if rate is None or electricity is None or heat is None:
        return None
    return co2 * rate * (electricity + heat * c_v)


def _capture_electricity(technical: pd.DataFrame, capture: str) -> float | None:
    return _sum_inputs(technical, capture, ("electricity-input", "compression-electricity-input"))


def _capture_heat_credit(technical: pd.DataFrame, capture: str) -> float | None:
    output = _get(technical, capture, "heat-output")
    compression = _get(technical, capture, "compression-heat-output")
    demand = _get(technical, capture, "heat-input")
    if None in {output, compression, demand}:
        return None
    return output + compression - demand


def _sum_inputs(technical: pd.DataFrame, tech: str, names: tuple[str, ...]) -> float | None:
    total = 0.0
    for name in names:
        value = _get(technical, tech, name)
        if value is None:
            return None
        total += value
    return total


def _annual_capital(costs: pd.DataFrame, tech: str) -> float | None:
    """Planning-year annualised investment, in EUR per MW-year."""
    investment = _get(costs, tech, "investment")
    if investment is None:
        return None
    discount = _get(costs, tech, "discount rate")
    if discount is None:
        discount = _DISCOUNT_RATE
    lifetime = _get(costs, tech, "lifetime")
    if lifetime is None:
        lifetime = _LIFETIME
    if lifetime <= 0.0:
        return None
    fom = _get(costs, tech, "FOM") or 0.0
    if discount == 0.0:
        annuity = 1.0 / lifetime
    else:
        annuity = discount / (1.0 - (1.0 + discount) ** (-lifetime))
    return (annuity + fom / 100.0) * investment


def _write_port(frame, name: str, column: str, value: float) -> bool:
    if _close(frame.at[name, column], value):
        return False
    frame.at[name, column] = value
    return True


def _write_cost(frame, name: str, column: str, before: dict, after: dict) -> bool:
    if column not in frame.columns:
        return False
    current = float(frame.at[name, column])
    absolute = "capital" if column == "capital_cost" else "marginal"
    factor = "capital_factor" if column == "capital_cost" else "marginal_factor"
    if absolute in before and absolute in after and _close(current, before[absolute]):
        return _write_port(frame, name, column, after[absolute])
    if factor in before and factor in after and not _close(before[factor], 0.0):
        updated = current * after[factor] / before[factor]
        return _write_port(frame, name, column, updated)
    return False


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


def _get(costs: pd.DataFrame, tech: str, param: str) -> float | None:
    try:
        value = costs.at[tech, param]
    except KeyError:
        return None
    if value is None or pd.isna(value):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if pd.isna(number):
        return None
    return number


def _close(value, target: float) -> bool:
    if pd.isna(value) or pd.isna(target):
        return False
    value = float(value)
    target = float(target)
    return abs(value - target) <= max(1e-5, 1e-5 * abs(target))
