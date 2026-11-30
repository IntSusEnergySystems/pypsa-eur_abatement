# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Resource cost, emissions and the technology marginal abatement cost.

The carbon payment is in the solver objective and is not part of the resource
cost. Resource cost is annualised investment plus operation.

For technology ``i``, removed from the priced reference:

    delta_emissions = emissions_without - emissions_full
    delta_cost = cost_full - cost_without
    MAC = delta_cost / delta_emissions

A negative MAC means the technology cuts emissions and also lowers resource cost.
"""

from __future__ import annotations

import math

import pandas as pd
import pypsa

from tmac.common import ATMOSPHERE_STORE, EXCLUSIONS


def represented_years(network: pypsa.Network) -> float:
    weightings = network.snapshot_weightings
    column = "objective" if "objective" in weightings.columns else weightings.columns[0]
    return float(weightings[column].sum()) / 8760.0


def annual_co2_tonnes(network: pypsa.Network) -> float:
    """Final atmosphere-store level divided by the number of represented years."""
    if ATMOSPHERE_STORE not in network.stores.index:
        raise ValueError(f"Network has no {ATMOSPHERE_STORE!r} store.")
    if ATMOSPHERE_STORE not in network.stores_t.e.columns:
        raise ValueError(f"Network has no time series for {ATMOSPHERE_STORE!r}.")
    years = represented_years(network)
    if years <= 0:
        raise ValueError("Snapshot weightings sum to zero.")
    period_tonnes = float(network.stores_t.e[ATMOSPHERE_STORE].iloc[-1])
    return period_tonnes / years


def resource_cost(network: pypsa.Network) -> float:
    """Annual capital plus operating cost, excluding the carbon payment."""
    capital = float(network.statistics.capex().sum())
    operating = float(network.statistics.opex().sum())
    return capital + operating


def marginal_abatement_cost(
    cost_full: float,
    emissions_full: float,
    cost_without: float,
    emissions_without: float,
) -> float:
    """EUR per tonne. NaN when the technology does not change emissions."""
    delta_emissions = float(emissions_without) - float(emissions_full)
    delta_cost = float(cost_full) - float(cost_without)
    if delta_emissions == 0.0 or not math.isfinite(delta_emissions):
        return math.nan
    return delta_cost / delta_emissions


def mac_table(reference: dict, counterfactuals: list[dict]) -> pd.DataFrame:
    """One row per removed technology.

    ``reference`` and each counterfactual need ``cost`` and ``emissions`` in
    EUR/year and tonnes/year. Each counterfactual also needs ``technology``.
    """
    titles = {key: title for key, _label, title in EXCLUSIONS}
    rows = []
    for item in counterfactuals:
        delta_emissions = float(item["emissions"]) - float(reference["emissions"])
        delta_cost = float(reference["cost"]) - float(item["cost"])
        rows.append(
            {
                "technology": item["technology"],
                "label": titles.get(item["technology"], item["technology"]),
                "cost_full": float(reference["cost"]),
                "emissions_full": float(reference["emissions"]),
                "cost_without": float(item["cost"]),
                "emissions_without": float(item["emissions"]),
                "delta_cost": delta_cost,
                "delta_emissions_t": delta_emissions,
                "mac_eur_per_t": marginal_abatement_cost(
                    reference["cost"],
                    reference["emissions"],
                    item["cost"],
                    item["emissions"],
                ),
            }
        )
    frame = pd.DataFrame(rows)
    if frame.empty:
        return frame
    return frame.sort_values("mac_eur_per_t", kind="mergesort").reset_index(drop=True)
