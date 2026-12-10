# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Draw the carbon-price curve from solved CPAC networks. No solve is started."""

from __future__ import annotations

import pandas as pd
import pypsa

from cpac.common import PRICES, RESULTS_DIR, solved_network_path
from cpac.figures import figure_capacity, figure_costs, figure_curve, figure_supply
from cpac.series import CAPACITY_ORDER, COST_ORDER, SUPPLY_ORDER, capacity_gw, cost_bn, supply_twh
from cpac.stack import BANDS, attribute, snapshot
from smac.common import YEARS


def _year_frame(year: int) -> dict[str, pd.DataFrame] | None:
    missing = [price for price in PRICES if not solved_network_path(year, price).exists()]
    if missing:
        print(
            f"Leave the {year} carbon-price curve out: {len(missing)} prices are not solved.",
            flush=True,
        )
        return None
    states = {}
    stores = {}
    capacity_rows = []
    cost_rows = []
    total_rows = []
    supply_rows = []
    for price in PRICES:
        network = pypsa.Network(solved_network_path(year, price))
        states[price] = snapshot(network)
        stores[price] = states[price]["store"]
        installed = capacity_gw(network)
        for name in CAPACITY_ORDER:
            capacity_rows.append(
                {"year": year, "price": price, "technology": name, "capacity_gw": installed[name]}
            )
        costs = cost_bn(network, price)
        for kind in ("capital", "operating"):
            for name in COST_ORDER:
                cost_rows.append(
                    {"year": year, "price": price, "kind": kind, "technology": name, "value_bn": costs[kind][name]}
                )
        total_rows.append(
            {
                "year": year,
                "price": price,
                "capital_bn": sum(costs["capital"].values()),
                "operating_bn": sum(costs["operating"].values()),
                "carbon_payment_bn": costs["carbon_payment_bn"],
            }
        )
        supplied = supply_twh(network)
        for name in SUPPLY_ORDER:
            kind = "heat" if name in {"Heat pumps", "Electric boilers", "Oil boilers", "Gas boilers"} else "electricity"
            supply_rows.append(
                {"year": year, "price": price, "kind": kind, "technology": name, "energy_twh": supplied[name]}
            )
        print(f"Read {year} at {price} EUR/t", flush=True)
    baseline_price = PRICES[0]
    rows = []
    for price in PRICES:
        bands = attribute(states[baseline_price], states[price])
        for name in BANDS:
            rows.append(
                {
                    "year": year,
                    "price": price,
                    "technology": name,
                    "reduction_mt": bands.get(name, 0.0) / 1e6,
                    "store_mt": stores[price] / 1e6,
                }
            )
    return {
        "curve": pd.DataFrame(rows),
        "capacity": pd.DataFrame(capacity_rows),
        "costs": pd.DataFrame(cost_rows),
        "totals": pd.DataFrame(total_rows),
        "supply": pd.DataFrame(supply_rows),
    }


def write(years: list[int] | None = None) -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    frames = []
    for year in years or list(YEARS):
        tables = _year_frame(year)
        if tables is None:
            continue
        figures = RESULTS_DIR / "figures"
        tables["curve"].to_csv(RESULTS_DIR / f"price_curve_{year}.csv", index=False)
        tables["capacity"].to_csv(RESULTS_DIR / f"capacity_{year}.csv", index=False)
        tables["costs"].to_csv(RESULTS_DIR / f"costs_{year}.csv", index=False)
        tables["totals"].to_csv(RESULTS_DIR / f"cost_totals_{year}.csv", index=False)
        tables["supply"].to_csv(RESULTS_DIR / f"supply_{year}.csv", index=False)
        figure_curve(tables["curve"], year, figures / f"figure_price_curve_{year}.png")
        figure_capacity(tables["capacity"], year, figures / f"figure_capacity_{year}.png")
        figure_costs(tables["costs"], tables["totals"], year, figures / f"figure_costs_{year}.png")
        figure_supply(tables["supply"], year, figures / f"figure_supply_{year}.png")
        frames.append(tables["curve"])
        print(f"Wrote the {year} carbon-price figures.", flush=True)
    if frames:
        pd.concat(frames, ignore_index=True).to_csv(RESULTS_DIR / "price_curve_all.csv", index=False)
