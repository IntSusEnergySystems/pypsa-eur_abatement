# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Annual resource cost and atmosphere CO2 of one solved network.

The carbon payment is in the solver objective and is not part of the resource
cost. Resource cost is annualised investment plus operation.
"""

from __future__ import annotations

import pypsa

from smac.common import ATMOSPHERE_STORE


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
