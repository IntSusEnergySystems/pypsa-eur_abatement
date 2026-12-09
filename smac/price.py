# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Charge a CO2 price on the final atmosphere-store level.

SMAC and CPAC both use this. A positive price penalises emissions. A negative
price pays the system to emit. The payment stays out of the resource cost.
"""

from __future__ import annotations

from pathlib import Path

from smac.common import ATMOSPHERE_BUS


def configured_co2_price(config: dict) -> float | None:
    """Price from the enabled SMAC or CPAC block, or None when neither sets one."""
    for key in ("smac", "cpac"):
        block = config.get(key) or {}
        if not block.get("enable"):
            continue
        price = block.get("co2_price", None)
        if price is None:
            return None
        return float(price)
    return None


def add_co2_price(network, price_eur_per_tonne: float, snapshots) -> None:
    """Add ``price *`` final atmosphere-store level to the objective."""
    stores = network.stores.index[network.stores.bus.astype(str) == ATMOSPHERE_BUS]
    if len(stores) == 0:
        raise ValueError("Network has no store on the co2 atmosphere bus.")
    model = getattr(network, "model", None)
    if model is None:
        raise RuntimeError("Create the optimisation model before adding the CO2 price.")
    level = model["Store-e"].loc[snapshots[-1], stores].sum()
    priced = model.objective.expression + float(price_eur_per_tonne) * level
    model.add_objective(priced, overwrite=True)


def read_shadow_price(path: Path) -> float:
    """Carbon price from ``CO2Limit-upper``, in EUR per tonne of the store."""
    import xarray as xr

    with xr.open_dataset(path) as dataset:
        names = [str(name) for name in dataset["global_constraints_i"].values]
        if "CO2Limit-upper" not in names:
            raise ValueError(f"{path} has no CO2Limit-upper dual.")
        index = names.index("CO2Limit-upper")
        return -float(dataset["global_constraints_mu"].values[index])
