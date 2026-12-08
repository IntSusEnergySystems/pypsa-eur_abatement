# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Read one priced network and price each technology against its fossil plant."""

from __future__ import annotations

import pandas as pd
import pypsa

from tsmac.common import TECHNOLOGIES
from tsmac.metrics import BOILER_OVERDIMENSION, abatement_cost, replacement, reported_abatement_cost

ELECTRICITY_FOSSIL = ("CCGT", "CCGT CC", "OCGT", "coal", "coal CC", "oil", "lignite")


def _weight(network: pypsa.Network) -> pd.Series:
    weightings = network.snapshot_weightings
    column = "objective" if "objective" in weightings.columns else weightings.columns[0]
    return weightings[column].astype(float)


def _annual_hours(network: pypsa.Network) -> float:
    weight = _weight(network)
    years = float(weight.sum()) / 8760.0
    if years <= 0.0:
        raise ValueError("Snapshot weightings sum to zero.")
    return float(weight.sum()) / years


def _generator_energy_and_cost(network: pypsa.Network, carriers: tuple[str, ...]) -> tuple[float, float]:
    table = network.generators
    chosen = table.index[table["carrier"].astype(str).isin(carriers)]
    if len(chosen) == 0:
        return 0.0, 0.0
    weight = _weight(network)
    dispatch = network.generators_t.p.reindex(columns=chosen).fillna(0.0)
    energy = dispatch.mul(weight, axis=0).sum()
    capex = float((table.loc[chosen, "capital_cost"].astype(float) * table.loc[chosen, "p_nom_opt"].astype(float)).sum())
    opex = float((table.loc[chosen, "marginal_cost"].astype(float) * energy).sum())
    return float(energy.sum()), capex + opex


def _link_input(network: pypsa.Network, names: pd.Index) -> pd.DataFrame:
    """Hourly fuel or electricity into the link, positive when the link consumes it."""
    flow = network.links_t.p0.reindex(columns=names).fillna(0.0)
    if float(flow.sum().sum()) < 0.0:
        flow = -flow
    return flow


def electricity_intensity(network: pypsa.Network) -> float:
    """Fossil CO2 per MWh of electricity produced in the priced system."""
    weight = _weight(network)
    buses = network.buses
    alternating = set(buses.index[buses["carrier"].astype(str).eq("AC")])
    links = network.links
    fossil = links.index[
        links["bus1"].isin(alternating)
        & links["bus2"].astype(str).eq("co2 atmosphere")
        & links["carrier"].astype(str).isin(ELECTRICITY_FOSSIL)
    ]
    produced = 0.0
    emitted = 0.0
    if len(fossil):
        fuel = _link_input(network, fossil).mul(weight, axis=0).sum()
        emitted = float((fuel * links.loc[fossil, "efficiency2"].astype(float)).sum())
        produced += float((fuel * links.loc[fossil, "efficiency"].astype(float)).sum())
    generators = network.generators
    generating = generators.index[generators["bus"].isin(alternating)]
    if len(generating):
        produced += float(
            network.generators_t.p.reindex(columns=generating).fillna(0.0).mul(weight, axis=0).sum().sum()
        )
    other = links.index[links["bus1"].isin(alternating)].difference(fossil)
    if len(other):
        incoming = _link_input(network, other).mul(weight, axis=0).sum()
        produced += float((incoming * links.loc[other, "efficiency"].astype(float)).clip(lower=0.0).sum())
    if produced <= 0.0:
        return 0.0
    return max(emitted, 0.0) / produced


def _electrolysis(network: pypsa.Network, costs: pd.DataFrame, hours: float) -> dict:
    links = network.links
    chosen = links.index[links["carrier"].astype(str).eq("H2 Electrolysis")]
    weight = _weight(network)
    electricity_in = _link_input(network, chosen).mul(weight, axis=0).sum()
    electricity = float(electricity_in.sum())
    efficiency = links.loc[chosen, "efficiency"].astype(float)
    hydrogen = float((electricity_in * efficiency).sum())
    capex = float(
        (links.loc[chosen, "capital_cost"].astype(float) * links.loc[chosen, "p_nom_opt"].astype(float)).sum()
    )
    prices = network.buses_t.marginal_price
    power_cost = 0.0
    flow = _link_input(network, chosen)
    for name in chosen:
        bus = links.at[name, "bus0"]
        power_cost += float((flow[name] * prices[bus].astype(float) * weight).sum())
    intensity = electricity_intensity(network)
    emissions = electricity * intensity
    plant = replacement(costs, "SMR", hydrogen, hours)
    return _row(
        "electrolysis",
        "Electrolysis",
        "hydrogen",
        "SMR",
        hydrogen,
        capex + power_cost,
        emissions,
        plant,
        "Electricity is valued at the priced bus marginal price and is not in the link cost. "
        "Its emissions are the priced system's fossil electricity intensity.",
    )


def _renovation(network: pypsa.Network, costs: pd.DataFrame, hours: float) -> dict:
    table = network.generators
    chosen = table.index[table["carrier"].astype(str).eq("retrofitting")]
    weight = _weight(network)
    dispatch = network.generators_t.p.reindex(columns=chosen).fillna(0.0)
    energy = dispatch.mul(weight, axis=0).sum()
    heat = float(energy.sum())
    capex = float(
        (table.loc[chosen, "capital_cost"].astype(float) * table.loc[chosen, "p_nom_opt"].astype(float)).sum()
    )
    buses = network.buses["carrier"].astype(str)
    saved = pd.Series(0.0, index=["central", "decentral"])
    for name, annual in energy.items():
        carrier = buses.get(table.at[name, "bus"], "")
        side = "central" if "urban central" in carrier else "decentral"
        saved[side] += float(annual)
    fossil_cost = 0.0
    fossil_emissions = 0.0
    output_mw = 0.0
    for side, annual in saved.items():
        if annual == 0.0:
            continue
        key = f"{side} gas boiler"
        plant = replacement(
            costs,
            key,
            annual,
            hours,
            overdimension=BOILER_OVERDIMENSION[side],
        )
        fossil_cost += plant["cost"]
        fossil_emissions += plant["emissions_t"]
        output_mw += plant["output_mw"]
    cost = abatement_cost(capex, fossil_cost, 0.0, fossil_emissions)
    return {
        "technology": "renovation",
        "label": "Renovation",
        "service": "heat",
        "fossil": "gas boiler",
        "output_mwh": heat,
        "technology_cost": capex,
        "technology_emissions_t": 0.0,
        "fossil_cost": fossil_cost,
        "fossil_emissions_t": fossil_emissions,
        "fossil_output_mw": output_mw,
        "abatement_eur_per_t": reported_abatement_cost(heat, cost),
        "note": _note(
            heat,
            "Heat saved by retrofitting is supplied by a new gas boiler of the same heat system. "
            "Central boilers use the central cost; other saved heat uses the decentral boiler and its 1.1 overbuild.",
        ),
    }


def _row(technology, label, service, fossil, output, technology_cost, technology_emissions, plant, note) -> dict:
    return {
        "technology": technology,
        "label": label,
        "service": service,
        "fossil": fossil,
        "output_mwh": output,
        "technology_cost": technology_cost,
        "technology_emissions_t": technology_emissions,
        "fossil_cost": plant["cost"],
        "fossil_emissions_t": plant["emissions_t"],
        "fossil_output_mw": plant["output_mw"],
        "abatement_eur_per_t": reported_abatement_cost(
            output,
            abatement_cost(
                technology_cost,
                plant["cost"],
                technology_emissions,
                plant["emissions_t"],
            ),
        ),
        "note": _note(output, note),
    }


def _note(output_mwh: float, note: str) -> str:
    if float(output_mwh) < 1.0e6:
        return "Shown as zero because the priced run produces less than 1 TWh. " + note
    return note


def _names(table: pd.DataFrame, carriers: tuple[str, ...]) -> pd.Index:
    if table is None or len(table) == 0 or "carrier" not in table.columns:
        return pd.Index([])
    found = table["carrier"].astype(str)
    return table.index[found.isin(carriers)]


def _component_capital(table: pd.DataFrame, names: pd.Index, nominal: str) -> float:
    if len(names) == 0 or "capital_cost" not in table.columns:
        return 0.0
    column = nominal if nominal in table.columns else nominal.replace("_opt", "")
    if column not in table.columns:
        return 0.0
    return float((table.loc[names, "capital_cost"].astype(float) * table.loc[names, column].astype(float)).sum())


def _electricity_buses(network: pypsa.Network) -> set[str]:
    carrier = network.buses["carrier"].astype(str)
    return set(network.buses.index[carrier.isin(["AC", "low voltage"])])


def _port_flow(network: pypsa.Network, name: str, port: int) -> pd.Series:
    flows = getattr(network.links_t, f"p{port}")
    return flows[name].astype(float) if name in flows.columns else pd.Series(0.0, index=network.snapshots)


def _batteries(network: pypsa.Network, costs: pd.DataFrame, hours: float) -> dict:
    """Electricity discharged by utility and home batteries, against a new OCGT."""
    links = network.links
    stores = network.stores
    chargers = _names(links, ("battery charger", "home battery charger"))
    dischargers = _names(links, ("battery discharger", "home battery discharger"))
    stored = _names(stores, ("battery", "home battery"))
    weight = _weight(network)
    prices = network.buses_t.marginal_price
    electric = _electricity_buses(network)
    consumed = 0.0
    delivered = 0.0
    power_cost = 0.0
    for name in list(chargers) + list(dischargers):
        for port, column in enumerate(column for column in links.columns if str(column).startswith("bus")):
            bus = str(links.at[name, column])
            if bus not in electric or bus not in prices.columns:
                continue
            flow = _port_flow(network, name, port)
            if name in chargers:
                take = flow.clip(lower=0.0)
                consumed += float((take * weight).sum())
                power_cost += float((take * prices[bus].astype(float) * weight).sum())
            else:
                delivered += float(((-flow).clip(lower=0.0) * weight).sum())
    capex = _component_capital(stores, stored, "e_nom_opt")
    capex += _component_capital(links, chargers, "p_nom_opt")
    capex += _component_capital(links, dischargers, "p_nom_opt")
    plant = replacement(costs, "OCGT", delivered, hours)
    return _row(
        "batteries",
        "Batteries",
        "electricity",
        "OCGT",
        delivered,
        capex + power_cost,
        consumed * electricity_intensity(network),
        plant,
        "Utility and home batteries are compared with a new OCGT that generates the electricity they discharge. "
        "Charging electricity is valued at the bus marginal price. Electric-vehicle batteries are not included.",
    )


def _heat_pumps(network: pypsa.Network, costs: pd.DataFrame, hours: float) -> dict:
    """Heat delivered by heat pumps, against a new gas boiler of the same system."""
    links = network.links
    chosen = links.index[links["carrier"].astype(str).str.contains("heat pump")]
    weight = _weight(network)
    prices = network.buses_t.marginal_price
    heat = 0.0
    capex = _component_capital(links, chosen, "p_nom_opt")
    power_cost = 0.0
    electricity = 0.0
    saved = {"central": 0.0, "decentral": 0.0}
    for name in chosen:
        produced = (-_port_flow(network, name, 0)).clip(lower=0.0)
        annual_heat = float((produced * weight).sum())
        heat += annual_heat
        side = "central" if "urban central" in str(links.at[name, "carrier"]) else "decentral"
        saved[side] += annual_heat
        bus = str(links.at[name, "bus1"])
        if bus in prices.columns:
            drawn = _port_flow(network, name, 1).clip(lower=0.0)
            electricity += float((drawn * weight).sum())
            power_cost += float((drawn * prices[bus].astype(float) * weight).sum())
    fossil_cost = 0.0
    fossil_emissions = 0.0
    output_mw = 0.0
    for side, annual in saved.items():
        if annual == 0.0:
            continue
        plant = replacement(
            costs,
            f"{side} gas boiler",
            annual,
            hours,
            overdimension=BOILER_OVERDIMENSION[side],
        )
        fossil_cost += plant["cost"]
        fossil_emissions += plant["emissions_t"]
        output_mw += plant["output_mw"]
    plant = {"cost": fossil_cost, "emissions_t": fossil_emissions, "output_mw": output_mw}
    return _row(
        "heatpumps",
        "Heat pumps",
        "heat",
        "gas boiler",
        heat,
        capex + power_cost,
        electricity * electricity_intensity(network),
        plant,
        "Heat pumps are compared with a new gas boiler supplying the same heat. "
        "Central pumps use the central boiler. Other pumps use the decentral boiler and its 1.1 overbuild. "
        "Electricity is valued at the bus marginal price.",
    )


def _hydrogen_network(network: pypsa.Network, costs: pd.DataFrame, hours: float) -> dict:
    """Hydrogen moved on pipelines, against a new SMR producing that hydrogen."""
    links = network.links
    stores = network.stores
    pipes = _names(links, ("H2 pipeline", "H2 pipeline retrofitted"))
    stored = _names(stores, ("H2 Store",))
    weight = _weight(network)
    moved = 0.0
    if len(pipes):
        moved = float(network.links_t.p0.reindex(columns=pipes).fillna(0.0).abs().mul(weight, axis=0).sum().sum())
    capex = _component_capital(links, pipes, "p_nom_opt") + _component_capital(stores, stored, "e_nom_opt")
    plant = replacement(costs, "SMR", moved, hours)
    return _row(
        "hydrogen",
        "Hydrogen network",
        "hydrogen",
        "SMR",
        moved,
        capex,
        0.0,
        plant,
        "Pipelines, retrofitted pipelines and hydrogen stores are compared with a new SMR that produces "
        "the hydrogen the pipelines move. Hydrogen crossing several pipelines is counted on each one. "
        "The electrolyser that makes the hydrogen is not included.",
    )


def _co2_network(network: pypsa.Network, costs: pd.DataFrame, hours: float) -> dict:
    """CO2 moved in pipelines, against venting that CO2."""
    del costs
    links = network.links
    pipes = _names(links, ("CO2 pipeline",))
    weight = _weight(network)
    tonnes = 0.0
    if len(pipes):
        tonnes = float(network.links_t.p0.reindex(columns=pipes).fillna(0.0).abs().mul(weight, axis=0).sum().sum())
    capex = _component_capital(links, pipes, "p_nom_opt")
    plant = {"cost": 0.0, "emissions_t": tonnes, "output_mw": tonnes / hours if hours else 0.0}
    return _row(
        "co2",
        "CO2 network",
        "co2",
        "venting",
        tonnes,
        capex,
        0.0,
        plant,
        "The CO2 network is compared with venting the CO2 the pipelines move. "
        "Only the pipeline cost is included, not the capture plants. Output is tonnes of CO2.",
    )


def _transmission(network: pypsa.Network, costs: pd.DataFrame, hours: float) -> dict:
    """Electricity moved on AC lines and DC links, against a new local CCGT."""
    weight = _weight(network)
    moved = float(network.lines_t.p0.abs().mul(weight, axis=0).sum().sum())
    lines = network.lines
    nominal = "s_nom_opt" if "s_nom_opt" in lines.columns else "s_nom"
    capex = float((lines["capital_cost"].astype(float) * lines[nominal].astype(float)).sum())
    links = network.links
    direct = _names(links, ("DC",))
    if len(direct):
        moved += float(network.links_t.p0.reindex(columns=direct).fillna(0.0).abs().mul(weight, axis=0).sum().sum())
        capex += _component_capital(links, direct, "p_nom_opt")
    plant = replacement(costs, "CCGT", moved, hours)
    return _row(
        "transmission",
        "Transmission",
        "electricity",
        "CCGT",
        moved,
        capex,
        0.0,
        plant,
        "AC lines and DC links are compared with a new CCGT generating the electricity they move. "
        "Electricity that crosses several borders is counted on each border.",
    )


def technology_table(network: pypsa.Network, costs: pd.DataFrame) -> pd.DataFrame:
    """One row per technology for one priced year."""
    hours = _annual_hours(network)
    rows = []
    for item in TECHNOLOGIES:
        if item["technology"] == "electrolysis":
            rows.append(_electrolysis(network, costs, hours))
            continue
        if item["technology"] == "renovation":
            rows.append(_renovation(network, costs, hours))
            continue
        if item["technology"] == "batteries":
            rows.append(_batteries(network, costs, hours))
            continue
        if item["technology"] == "heatpumps":
            rows.append(_heat_pumps(network, costs, hours))
            continue
        if item["technology"] == "hydrogen":
            rows.append(_hydrogen_network(network, costs, hours))
            continue
        if item["technology"] == "co2":
            rows.append(_co2_network(network, costs, hours))
            continue
        if item["technology"] == "transmission":
            rows.append(_transmission(network, costs, hours))
            continue
        output, technology_cost = _generator_energy_and_cost(network, item["carriers"])
        plant = replacement(costs, item["fossil"], output, hours)
        rows.append(
            _row(
                item["technology"],
                item["label"],
                item["service"],
                item["fossil"],
                output,
                technology_cost,
                0.0,
                plant,
                "Direct emissions are zero. The gas plant delivers the same annual electricity and runs flat for the year.",
            )
        )
    return pd.DataFrame(rows)
