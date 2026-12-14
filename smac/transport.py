# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Turn the exogenous electric-vehicle share into combustion vehicles.

The priced system keeps the land-transport shares from the config. Removing
electric vehicles keeps that same traffic, but every vehicle is an internal
combustion engine. Chargers, vehicle-to-grid and the EV batteries are closed,
so the fleet cannot store electricity either.
"""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd
import yaml

from smac.common import ATMOSPHERE_BUS, ROOT

logger = logging.getLogger(__name__)

_EV_LOAD = "land transport EV"
_ICE_LOAD = "land transport oil"
_FUEL_CELL_LOAD = "land transport fuel cell"
_EV_LINK = frozenset({"BEV charger", "V2G"})
_EV_STORE = "EV battery"
_OIL_SUPPLY = ("land transport oil", "agriculture machinery oil", "shipping oil")


def apply_ice_vehicles(network, planning_year: int) -> int:
    """Serve all land-transport traffic with combustion engines."""
    if planning_year is None:
        raise ValueError("Electric-vehicle removal needs the planning year.")
    shares = transport_shares(int(planning_year))
    total = shares["ice"] + shares["electric"] + shares["fuel_cell"]
    if shares["electric"] <= 0:
        raise ValueError(f"The {planning_year} electric-vehicle share is already zero.")
    if total <= 0:
        raise ValueError(f"The {planning_year} land-transport shares sum to zero.")

    changed = 0
    oil = _names(network.loads, _ICE_LOAD)
    if shares["ice"] > 0 and oil:
        changed += _scale_loads(network, oil, total / shares["ice"])
    else:
        changed += _install_ice(network, _nodes(network), total)
    changed += _zero_loads(network, _names(network.loads, _EV_LOAD))
    changed += _zero_loads(network, _names(network.loads, _FUEL_CELL_LOAD))
    changed += _close_capacity(
        network.links,
        _names(network.links, _EV_LINK),
        "p_nom",
        "p_nom_extendable",
        "p_nom_max",
        "p_nom_min",
    )
    changed += _close_capacity(
        network.stores,
        _names(network.stores, _EV_STORE),
        "e_nom",
        "e_nom_extendable",
        "e_nom_max",
        "e_nom_min",
    )
    if changed == 0:
        raise ValueError("No electric-vehicle components found.")
    logger.info(
        "Assigned electric-vehicle traffic to combustion engines on %s components.",
        changed,
    )
    return changed


def transport_shares(year: int) -> dict[str, float]:
    """Exogenous land-transport shares for ``year`` from the default config."""
    sector = _sector()
    return {
        "ice": _year_value(sector["land_transport_ice_share"], year),
        "electric": _year_value(sector["land_transport_electric_share"], year),
        "fuel_cell": _year_value(sector["land_transport_fuel_cell_share"], year),
    }


def combustion_energy(distance: pd.DataFrame, temperature: pd.DataFrame, share: float) -> pd.DataFrame:
    """Oil demand of combustion vehicles carrying ``share`` of ``distance``."""
    from scripts.build_transport_demand import transport_degree_factor

    sector = _sector()
    heating = transport_degree_factor(
        temperature,
        sector["transport_heating_deadband_lower"],
        sector["transport_heating_deadband_upper"],
        sector["ICE_lower_degree_factor"],
        sector["ICE_upper_degree_factor"],
    )
    efficiency = float(sector["transport_ice_efficiency"]) / (1.0 + heating)
    return share * distance.div(efficiency)


def _install_ice(network, nodes: list[str], share: float) -> int:
    if not nodes:
        raise ValueError("No electric-vehicle loads to convert.")
    supply, intensity = _oil_supply(network)
    if ATMOSPHERE_BUS not in set(map(str, network.buses.index)):
        raise ValueError(f"Missing the {ATMOSPHERE_BUS} bus.")
    profile = _aggregate(combustion_energy(*_transport_inputs(nodes), share), network.snapshots)
    if profile.isna().any().any():
        raise ValueError("Combustion demand does not cover the network snapshots.")
    added = 0
    for node in nodes:
        bus = f"{node} land transport oil"
        if bus not in network.buses.index:
            network.add("Bus", bus, location=node, carrier=_ICE_LOAD, unit="land transport")
            added += 1
        if bus not in network.loads.index:
            network.add("Load", bus, bus=bus, carrier=_ICE_LOAD, p_set=0.0)
            added += 1
        network.loads_t.p_set[bus] = profile[node].reindex(network.snapshots)
        if bus not in network.links.index:
            network.add(
                "Link",
                bus,
                bus0=supply,
                bus1=bus,
                bus2=ATMOSPHERE_BUS,
                carrier=_ICE_LOAD,
                efficiency=1.0,
                efficiency2=intensity,
                p_nom_extendable=True,
            )
            added += 1
    return added


def _transport_inputs(nodes: list[str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    resources = ROOT / "resources"
    demand_path = resources / "transport_demand.csv"
    temperature_path = resources / "temp_air_total.nc"
    if not demand_path.exists() or not temperature_path.exists():
        raise FileNotFoundError(
            "A year with no combustion share needs resources/transport_demand.csv and resources/temp_air_total.nc."
        )
    import xarray as xr

    distance = pd.read_csv(demand_path, index_col=0, parse_dates=True)[nodes]
    temperature = xr.open_dataarray(temperature_path).to_pandas()[nodes]
    return distance, temperature


def _aggregate(hourly: pd.DataFrame, snapshots: pd.Index) -> pd.DataFrame:
    """Mean of the hours that belong to each network snapshot."""
    position = pd.Index(snapshots).searchsorted(hourly.index, side="right") - 1
    valid = (position >= 0) & (position < len(snapshots))
    grouped = hourly.loc[valid].groupby(pd.Index(snapshots)[position[valid]]).mean()
    return grouped.reindex(snapshots)


def _oil_supply(network) -> tuple[str, float]:
    links = getattr(network, "links", None)
    if links is None or len(links) == 0 or "carrier" not in links.columns:
        raise ValueError("No oil supply link to attach combustion vehicles to.")
    carrier = links["carrier"].astype(str)
    for name in _OIL_SUPPLY:
        chosen = links.index[carrier.eq(name)]
        if len(chosen) == 0:
            continue
        row = links.loc[chosen[0]]
        return str(row["bus0"]), float(row["efficiency2"])
    raise ValueError("No oil supply link to attach combustion vehicles to.")


def _nodes(network) -> list[str]:
    suffix = f" {_EV_LOAD}"
    return [name[: -len(suffix)] for name in _names(network.loads, _EV_LOAD) if str(name).endswith(suffix)]


def _names(table, carrier: str | frozenset[str]) -> list:
    if table is None or len(table) == 0 or "carrier" not in table.columns:
        return []
    values = table["carrier"].astype(str)
    if isinstance(carrier, frozenset):
        chosen = values.isin(carrier)
    else:
        chosen = values.eq(carrier)
    return list(table.index[chosen])


def _scale_loads(network, names: list, factor: float) -> int:
    for name in names:
        if "p_set" in network.loads.columns:
            network.loads.at[name, "p_set"] = float(network.loads.at[name, "p_set"]) * factor
        series = getattr(network, "loads_t", None)
        if series is not None and name in series.p_set.columns:
            series.p_set[name] = series.p_set[name] * factor
    return len(names)


def _zero_loads(network, names: list) -> int:
    for name in names:
        if "p_set" in network.loads.columns:
            network.loads.at[name, "p_set"] = 0.0
        series = getattr(network, "loads_t", None)
        if series is not None and name in series.p_set.columns:
            series.p_set[name] = 0.0
    return len(names)


def _close_capacity(table, names: list, nominal: str, extendable: str, maximum: str, minimum: str) -> int:
    if table is None or not names:
        return 0
    chosen = [name for name in names if name in table.index]
    if not chosen or nominal not in table.columns:
        return 0
    table.loc[chosen, nominal] = 0.0
    if extendable in table.columns:
        table.loc[chosen, extendable] = False
    if maximum in table.columns:
        table.loc[chosen, maximum] = 0.0
    if minimum in table.columns:
        table.loc[chosen, minimum] = 0.0
    return len(chosen)


def _sector() -> dict:
    path = Path(ROOT) / "config" / "config.default.yaml"
    with path.open(encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    sector = data.get("sector") if isinstance(data, dict) else None
    if not isinstance(sector, dict):
        raise ValueError(f"{path} has no sector block.")
    return sector


def _year_value(table: dict, year: int) -> float:
    if year in table:
        return float(table[year])
    if str(year) in table:
        return float(table[str(year)])
    raise KeyError(f"No land-transport share for {year}.")
