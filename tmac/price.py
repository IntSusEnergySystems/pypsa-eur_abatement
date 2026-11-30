# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Charge the CO2 price on the atmosphere store, inside the objective.

The price multiplies the same variable as ``CO2Limit-upper``: the final level
of the store on the ``co2 atmosphere`` bus. It is not written into the store's
``marginal_cost``, so the carbon payment stays out of the operating-cost
statistics. Resource cost is capital plus operation from those statistics.

The stored dual of the upper bound is negative. The price of one more tonne
is the negative of that dual, in EUR per tonne of the store. At the 6 hour
resolution the snapshot weights represent one year, so that tonne is also one
annual tonne.
"""

from __future__ import annotations

from pathlib import Path

from tmac.common import ATMOSPHERE_BUS


def configured_co2_price(config: dict) -> float | None:
    """Return the TMAC carbon price, or None when this run should not charge it.

    A MACC config has no ``tmac`` block, so it returns None. A reference run
    leaves the price null and keeps the CO2 constraint instead.
    """
    tmac = config.get("tmac") or {}
    if not tmac.get("enable"):
        return None
    price = tmac.get("co2_price", None)
    if price is None:
        return None
    return float(price)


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
