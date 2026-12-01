# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Engineering abatement cost of one service against one fossil plant.

The fossil plant delivers the same annual useful energy and runs flat across
the year. Its capital cost is the scenario cost of a new plant. The carbon
price is not added to either cost.
"""

from __future__ import annotations

import math

import pandas as pd

# A new heat boiler in the scenario is costed with this overbuild, matching
# sector.overdimension_heat_generators.
BOILER_OVERDIMENSION = {"central": 1.0, "decentral": 1.1}

# One terawatt hour. A smaller service is not reported as an abatement cost.
MINIMUM_OUTPUT_MWH = 1.0e6


def reported_abatement_cost(output_mwh: float, cost: float) -> float:
    """Zero when the priced technology produces less than 1 TWh."""
    if float(output_mwh) < MINIMUM_OUTPUT_MWH:
        return 0.0
    return float(cost)


def abatement_cost(
    cost_technology: float,
    cost_fossil: float,
    emissions_technology: float,
    emissions_fossil: float,
) -> float:
    """EUR per tonne. NaN when the fossil plant avoids no tonnes."""
    avoided = float(emissions_fossil) - float(emissions_technology)
    if avoided == 0.0 or not math.isfinite(avoided):
        return math.nan
    return (float(cost_technology) - float(cost_fossil)) / avoided


def replacement(
    costs: pd.DataFrame,
    technology: str,
    energy_mwh: float,
    hours: float,
    overdimension: float = 1.0,
) -> dict:
    """Annual cost and CO2 of a new plant delivering ``energy_mwh``.

    ``CCGT`` capital and marginal cost are per MWh of electricity. ``SMR``
    capital in the scenario is per MW of gas input. A gas boiler's fuel is
    priced on the gas bus, so it is added from the gas price and efficiency.
    """
    if hours <= 0.0:
        raise ValueError("The year must have a positive number of hours.")
    row = costs.loc[technology]
    efficiency = float(row["efficiency"])
    if efficiency <= 0.0:
        raise ValueError(f"{technology} has no positive efficiency.")
    gas_price = float(costs.at["gas", "fuel"])
    co2_per_fuel = float(costs.at["gas", "CO2 intensity"])
    fuel_mwh = float(energy_mwh) / efficiency
    emissions = fuel_mwh * co2_per_fuel
    output_mw = float(energy_mwh) / hours
    if technology == "SMR":
        capital_mw = fuel_mwh / hours
    else:
        capital_mw = output_mw
    capital = float(row["capital_cost"]) * overdimension * capital_mw
    if technology in {"CCGT", "OCGT"}:
        operating = float(row["marginal_cost"]) * float(energy_mwh)
    else:
        operating = gas_price * fuel_mwh + float(row["VOM"]) * float(energy_mwh)
    return {
        "cost": capital + operating,
        "emissions_t": emissions,
        "output_mw": output_mw,
        "capital": capital,
        "operating": operating,
    }
