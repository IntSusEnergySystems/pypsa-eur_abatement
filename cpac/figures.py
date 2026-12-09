# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Stacked emissions curve along the carbon-price ladder.

The top of the coloured area is the emissions of the lowest price. Each band
is the further reduction attributed to one technology. The lower edge is the
atmosphere store at that price, so it crosses zero when removal exceeds emissions.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from cpac.stack import BANDS
from smac.colors import color

FIGURE_DIR_NAME = "figures"


def figure_curve(frame: pd.DataFrame, year: int, path: Path) -> None:
    """``frame`` has columns price, technology and reduction_mt, plus store_mt on one row per price."""
    prices = list(dict.fromkeys(frame["price"]))
    stores = (
        frame.drop_duplicates("price").set_index("price")["store_mt"].reindex(prices).astype(float)
    )
    baseline = float(stores.iloc[0])
    figure, axis = plt.subplots(figsize=(11.2, 6.8))
    figure.set_layout_engine("none")
    top = pd.Series(baseline, index=prices, dtype=float)
    shown = False
    for name in BANDS:
        chosen = frame.loc[frame["technology"] == name].drop_duplicates("price").set_index("price")
        height = pd.Series(
            [float(chosen.at[price, "reduction_mt"]) if price in chosen.index else 0.0 for price in prices],
            index=prices,
        )
        if float(height.abs().max()) < 0.05:
            continue
        bottom = top - height
        axis.fill_between(prices, bottom, top, color=color(name), label=name, linewidth=0.4, edgecolor="white")
        top = bottom
        shown = True
    if not shown:
        axis.plot(prices, stores, color="#333333")
    axis.axhline(0.0, color="black", linewidth=0.7)
    axis.plot(prices, stores, color="#222222", linewidth=1.0, label="Atmosphere CO2")
    axis.set_xlabel("Carbon price (EUR/t)")
    axis.set_ylabel("Annual CO2 emissions (Mt/year)")
    axis.set_title(f"{year} emissions as the carbon price rises")
    axis.grid(True, linewidth=0.3)
    axis.legend(frameon=False, fontsize=8, loc="center left", bbox_to_anchor=(1.02, 0.5))
    note = (
        "The baseline is the lowest carbon price, where the system is paid to emit. "
        "Bands are the reduction from that baseline and sum to the fall in the atmosphere store. "
        "The store can go below zero when removal exceeds emissions. "
        "Transmission and batteries have no direct emissions, so their effect sits inside the electricity bands."
    )
    figure.text(0.01, 0.01, note, fontsize=7.5, ha="left", va="bottom")
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.subplots_adjust(left=0.08, right=0.78, bottom=0.18, top=0.92)
    figure.savefig(path, dpi=150)
    plt.close(figure)
