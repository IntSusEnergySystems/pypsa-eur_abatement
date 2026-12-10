# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Stacked emissions curve along the carbon-price ladder.

The top of the coloured area is the emissions of the lowest price. Each band
is the further reduction attributed to one technology. The lower edge is the
atmosphere store at that price, so it crosses zero when removal exceeds emissions.
"""

from __future__ import annotations

import textwrap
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
    figure, axis = plt.subplots(figsize=(11.2, 7.4))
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
    axis.legend(frameon=False, fontsize=7, loc="upper left", bbox_to_anchor=(1.02, 1.0))
    note = (
        "The baseline is the lowest carbon price, where the system is paid to emit. "
        "Each band is the reduction from that baseline, and the bands sum to the fall in the atmosphere store. "
        "The store can go below zero when removal exceeds emissions. "
        "Oil and gas boilers are not shown: the emissions they stop producing are shared by heat pumps and electric boilers in proportion to the extra heat each delivers. "
        "SMR is credited to electrolysis. BECCS is biomass with carbon capture. "
        "Transmission and batteries have no direct emissions, so their effect sits inside the electricity bands."
    )
    wrapped = "\n".join(textwrap.wrap(note, width=128))
    figure.text(0.01, 0.012, wrapped, fontsize=7.5, ha="left", va="bottom")
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.subplots_adjust(left=0.08, right=0.78, bottom=0.20, top=0.92)
    figure.savefig(path, dpi=150)
    plt.close(figure)


def _note(figure, text: str, width: int = 128) -> None:
    wrapped = "\n".join(textwrap.wrap(text, width=width))
    figure.text(0.01, 0.012, wrapped, fontsize=7.5, ha="left", va="bottom")


def _prices(frame: pd.DataFrame) -> list:
    return list(dict.fromkeys(frame["price"]))


def figure_capacity(frame: pd.DataFrame, year: int, path: Path) -> None:
    """Installed power against the carbon price. ``frame`` has price, technology, capacity_gw."""
    from cpac.series import CAPACITY_ORDER

    prices = _prices(frame)
    figure, axis = plt.subplots(figsize=(11.2, 6.6))
    figure.set_layout_engine("none")
    for name in CAPACITY_ORDER:
        chosen = frame.loc[frame["technology"] == name].drop_duplicates("price").set_index("price")
        values = [float(chosen.at[price, "capacity_gw"]) if price in chosen.index else 0.0 for price in prices]
        if max(values) < 1.0:
            continue
        axis.plot(prices, values, color=color(name), linewidth=2.0, label=name)
    axis.set_xlabel("Carbon price (EUR/t)")
    axis.set_ylabel("Installed capacity (GW)")
    axis.set_title(f"{year} capacity as the carbon price rises")
    axis.grid(True, linewidth=0.3)
    axis.legend(frameon=False, fontsize=7, loc="upper left", bbox_to_anchor=(1.02, 1.0))
    _note(
        figure,
        "Capacity is installed power from the solved network. "
        "Electric boilers are resistive heaters. BECCS is biomass with carbon capture. "
        "A technology below 1 GW at every price is left off. "
        "Transmission is not shown: adding line ratings together is not a capacity in GW.",
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.subplots_adjust(left=0.08, right=0.78, bottom=0.18, top=0.92)
    figure.savefig(path, dpi=150)
    plt.close(figure)


def figure_costs(costs: pd.DataFrame, totals: pd.DataFrame, year: int, path: Path) -> None:
    """Stacked capital and operating cost, and the carbon payment beside the resource cost."""
    from cpac.series import COST_ORDER

    prices = _prices(costs)
    figure, axes = plt.subplots(3, 1, figsize=(11.2, 10.2), sharex=True)
    figure.set_layout_engine("none")
    for axis, kind, title in (
        (axes[0], "capital", "Capital cost"),
        (axes[1], "operating", "Operating cost"),
    ):
        chosen = costs.loc[costs["kind"] == kind]
        layers = []
        labels = []
        for name in COST_ORDER:
            rows = chosen.loc[chosen["technology"] == name].drop_duplicates("price").set_index("price")
            values = [float(rows.at[price, "value_bn"]) if price in rows.index else 0.0 for price in prices]
            if max(abs(value) for value in values) < 2.0:
                continue
            layers.append(values)
            labels.append(name)
        if layers:
            axis.stackplot(prices, layers, colors=[color(name) for name in labels], labels=labels, linewidth=0.3)
        axis.set_ylabel("Billion EUR/year")
        axis.set_title(title)
        axis.grid(True, linewidth=0.3)
        axis.legend(frameon=False, fontsize=6.5, loc="upper left", bbox_to_anchor=(1.02, 1.0))
    totals = totals.drop_duplicates("price").set_index("price").reindex(prices)
    resource = totals["capital_bn"] + totals["operating_bn"]
    axes[2].plot(prices, resource, color="#222222", linewidth=2.0, label="Capital plus operation")
    axes[2].plot(prices, totals["carbon_payment_bn"], color="#9e9ac8", linewidth=2.0, label="Carbon payment")
    axes[2].axhline(0.0, color="black", linewidth=0.6)
    axes[2].set_ylabel("Billion EUR/year")
    axes[2].set_xlabel("Carbon price (EUR/t)")
    axes[2].set_title("Resource cost and the carbon payment")
    axes[2].grid(True, linewidth=0.3)
    axes[2].legend(frameon=False, fontsize=7, loc="upper left", bbox_to_anchor=(1.02, 1.0))
    _note(
        figure,
        "Capital and operation exclude the carbon payment. Groups below 2 billion EUR/year are left out of the stacks. "
        "The carbon payment is the carbon price times the atmosphere store. It is negative when the price is negative, and also when the store is negative, because removal is then paid for.",
        width=140,
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.subplots_adjust(left=0.08, right=0.76, bottom=0.12, top=0.96, hspace=0.38)
    figure.savefig(path, dpi=150)
    plt.close(figure)


def figure_supply(frame: pd.DataFrame, year: int, path: Path) -> None:
    """Electricity generation and heat delivered against the carbon price."""
    prices = _prices(frame)
    figure, axes = plt.subplots(2, 1, figsize=(11.2, 8.2), sharex=True)
    figure.set_layout_engine("none")
    panels = (
        (axes[0], "electricity", ("Solar", "Onshore wind", "Offshore wind", "Nuclear", "Gas plants", "Coal"), "Electricity generation"),
        (axes[1], "heat", ("Heat pumps", "Electric boilers", "Oil boilers", "Gas boilers"), "Heat delivered"),
    )
    for axis, kind, names, title in panels:
        chosen = frame.loc[frame["kind"] == kind]
        for name in names:
            rows = chosen.loc[chosen["technology"] == name].drop_duplicates("price").set_index("price")
            values = [float(rows.at[price, "energy_twh"]) if price in rows.index else 0.0 for price in prices]
            if max(values) < 1.0:
                continue
            axis.plot(prices, values, color=color(name), linewidth=2.0, label=name)
        axis.set_ylabel("TWh/year")
        axis.set_title(title)
        axis.grid(True, linewidth=0.3)
        axis.legend(frameon=False, fontsize=7, loc="upper left", bbox_to_anchor=(1.02, 1.0))
    axes[1].set_xlabel("Carbon price (EUR/t)")
    _note(
        figure,
        "Electricity is annual generation. Heat is annual heat delivered. "
        "Oil and gas boiler heat falls where heat pumps, and any extra electric boilers, take it over.",
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.subplots_adjust(left=0.08, right=0.78, bottom=0.14, top=0.94, hspace=0.28)
    figure.savefig(path, dpi=150)
    plt.close(figure)
