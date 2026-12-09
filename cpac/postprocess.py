# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Draw the carbon-price curve from solved CPAC networks. No solve is started."""

from __future__ import annotations

import pandas as pd
import pypsa

from cpac.common import PRICES, RESULTS_DIR, solved_network_path
from cpac.figures import figure_curve
from cpac.stack import BANDS, attribute, snapshot
from smac.common import YEARS


def _year_frame(year: int) -> pd.DataFrame | None:
    missing = [price for price in PRICES if not solved_network_path(year, price).exists()]
    if missing:
        print(
            f"Leave the {year} carbon-price curve out: {len(missing)} prices are not solved.",
            flush=True,
        )
        return None
    states = {}
    stores = {}
    for price in PRICES:
        network = pypsa.Network(solved_network_path(year, price))
        states[price] = snapshot(network)
        stores[price] = states[price]["store"]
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
    return pd.DataFrame(rows)


def write(years: list[int] | None = None) -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    frames = []
    for year in years or list(YEARS):
        frame = _year_frame(year)
        if frame is None:
            continue
        frame.to_csv(RESULTS_DIR / f"price_curve_{year}.csv", index=False)
        figure_curve(frame, year, RESULTS_DIR / "figures" / f"figure_price_curve_{year}.png")
        frames.append(frame)
        print(f"Wrote the {year} carbon-price curve.", flush=True)
    if frames:
        pd.concat(frames, ignore_index=True).to_csv(RESULTS_DIR / "price_curve_all.csv", index=False)
