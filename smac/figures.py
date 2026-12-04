# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Shapley abatement-cost charts. These files live under smac/results."""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
import pandas as pd

from smac.common import RESULTS_DIR, TECHNOLOGIES
from smac.permutations import removal_orders

FIGURE_DIR = RESULTS_DIR / "figures"
COLORS = {
    "solar": "#eeca3b",
    "onwind": "#54a24b",
    "offwind": "#88d27a",
    "nuclear": "#6b3fa0",
    "batteries": "#ff9da6",
    "electrolysis": "#17becf",
    "renovation": "#e45756",
    "transmission": "#4c78a8",
    "hydrogen": "#b279a2",
    "co2": "#f5627f",
    "heatpumps": "#f58518",
}
_SHORT = {
    "solar": "Solar",
    "onwind": "Onshore",
    "offwind": "Offshore",
    "nuclear": "Nuclear",
    "batteries": "Batteries",
    "electrolysis": "Electrolysis",
    "renovation": "Renovation",
    "transmission": "Grid",
    "hydrogen": "Hydrogen",
    "co2": "CO2",
    "heatpumps": "Heat pumps",
}


def figure_method() -> None:
    """The removal path, the two averages, and where each coalition comes from."""
    figure, axis = plt.subplots(figsize=(11.2, 6.4))
    axis.set_axis_off()
    axis.set_xlim(0, 12)
    axis.set_ylim(0, 10)
    steps = (
        (0.3, "All eleven\navailable"),
        (3.3, "Ten\navailable"),
        (6.3, "Fewer still\navailable"),
        (9.3, "None of the eleven\navailable"),
    )
    for left, text in steps:
        _box(axis, left, 7.15, 2.4, 1.45, text, "#f4f1ea")
    for left in (2.7, 5.7, 8.7):
        axis.add_patch(FancyArrowPatch((left, 7.85), (left + 0.55, 7.85), arrowstyle="-|>", mutation_scale=12, color="#333333"))
        axis.text(left + 0.28, 8.15, "ΔC, ΔE", ha="center", va="bottom", fontsize=8, color="#333333")
    axis.text(
        6.0,
        6.55,
        "ΔC = cost without the technology − cost with it.    ΔE = emissions without it − emissions with it.",
        ha="center",
        va="center",
        fontsize=9,
    )
    _box(axis, 0.3, 4.15, 3.6, 1.7, "φC\naverage of the ten ΔC\npositive: lower resource cost", "#f7e7c1")
    _box(axis, 4.2, 4.15, 3.6, 1.7, "φE\naverage of the ten ΔE\npositive: lower emissions", "#d9ead3")
    _box(axis, 8.1, 4.15, 3.6, 1.7, "Abatement cost\n−φC / φE\nnegative: cuts emissions\nand saves cost", "#d6e3f0")
    _box(axis, 0.3, 0.85, 3.6, 1.9, "Nothing frozen\nTMAC priced run\nread, not solved again", "#eeeeee")
    _box(axis, 4.2, 0.85, 3.6, 1.9, "One technology frozen\nTMAC exclusion\nread, not solved again", "#eeeeee")
    _box(axis, 8.1, 0.85, 3.6, 1.9, "Two or more frozen\nSMAC solve\nnew investment only", "#eeeeee")
    figure.suptitle("Shapley abatement cost: one removal order, then the average of ten", fontsize=13)
    figure.tight_layout()
    _save(figure, "figure_method.png")


def figure_removal_orders() -> None:
    """The shared removal orders. Each cell is the technology removed at that step."""
    orders = removal_orders()
    width = len(orders[0])
    figure, axis = plt.subplots(figsize=(max(11.2, width * 1.15), 0.55 * len(orders) + 1.6))
    for row, order in enumerate(orders):
        for column, technology in enumerate(order):
            axis.add_patch(
                plt.Rectangle((column, row), 1, 1, facecolor=COLORS[technology], edgecolor="white", linewidth=2)
            )
            axis.text(column + 0.5, row + 0.5, _SHORT[technology], ha="center", va="center", fontsize=7)
    axis.set_xlim(0, width)
    axis.set_ylim(0, len(orders))
    axis.invert_yaxis()
    axis.set_xticks([item + 0.5 for item in range(width)])
    axis.set_xticklabels([f"Step {item}" for item in range(1, width + 1)])
    axis.set_yticks([item + 0.5 for item in range(len(orders))])
    axis.set_yticklabels([f"Order {item}" for item in range(1, len(orders) + 1)])
    axis.tick_params(length=0)
    axis.set_title("Removal orders used in 2030, 2040 and 2050. Each row ends at the same fully restricted system.")
    figure.tight_layout()
    _save(figure, "figure_removal_orders.png")


def figure_year(frame: pd.DataFrame, year: int) -> None:
    """Abatement cost, the two contributions, the five marginals, and their sum."""
    _abatement_bars(frame, year)
    _contribution_bars(frame, year)
    marginals = frame.attrs.get("marginals")
    if isinstance(marginals, pd.DataFrame) and not marginals.empty:
        _marginal_spread(marginals, year)
    _additivity(frame, year)


def figure_horizons(frame: pd.DataFrame) -> None:
    """Grouped bars of the Shapley abatement cost across the solved years."""
    years = [int(year) for year in frame["year"].drop_duplicates()]
    technologies = list(dict.fromkeys(frame["technology"]))
    labels = list(dict.fromkeys(frame["label"]))
    figure, axis = plt.subplots(figsize=(10, 5.2))
    width = 0.8 / max(len(years), 1)
    for index, year in enumerate(years):
        chosen = frame.loc[frame["year"] == year].drop_duplicates("technology").set_index("technology")
        values = [float(chosen.at[key, "abatement_eur_per_t"]) if key in chosen.index else float("nan") for key in technologies]
        positions = [place + (index - (len(years) - 1) / 2) * width for place in range(len(technologies))]
        axis.bar(positions, values, width=width * 0.9, label=str(year))
    axis.axhline(0.0, color="black", linewidth=0.6)
    axis.set_xticks(range(len(labels)))
    axis.set_xticklabels(labels, rotation=20, ha="right")
    axis.set_ylabel("Shapley abatement cost (EUR/t CO2)")
    axis.grid(True, axis="y", linewidth=0.3)
    axis.legend(frameon=False, fontsize=8)
    figure.suptitle("Shapley abatement cost by planning year", fontsize=12)
    figure.tight_layout()
    _save(figure, "figure_shapley_horizons.png")
    _contribution_horizons(frame)


def _abatement_bars(frame: pd.DataFrame, year: int) -> None:
    ordered = frame.sort_values("abatement_eur_per_t", na_position="last")
    figure, axis = plt.subplots(figsize=(8.4, 4.8))
    axis.barh(
        ordered["label"],
        ordered["abatement_eur_per_t"],
        color=[COLORS[key] for key in ordered["technology"]],
    )
    axis.axvline(0.0, color="black", linewidth=0.6)
    axis.set_xlabel("Shapley abatement cost (EUR/t CO2)")
    axis.grid(True, axis="x", linewidth=0.3)
    figure.suptitle(f"{year} Shapley abatement cost, −φC / φE", fontsize=12)
    figure.tight_layout()
    _save(figure, f"figure_shapley_{year}.png")


def _contribution_bars(frame: pd.DataFrame, year: int) -> None:
    """The two averages before they are turned into a ratio."""
    ordered = frame.set_index("technology").loc[list(TECHNOLOGIES)].reset_index()
    labels = [_SHORT[key] for key in ordered["technology"]]
    figure, axes = plt.subplots(1, 2, figsize=(11.2, 4.8))
    axes[0].barh(labels, ordered["phi_cost"] / 1e9, color=[COLORS[key] for key in ordered["technology"]])
    axes[0].axvline(0.0, color="black", linewidth=0.6)
    axes[0].set_xlabel("Cost contribution (billion EUR/year)")
    axes[0].set_title("Positive: lower resource cost")
    axes[1].barh(labels, ordered["phi_emissions_t"] / 1e6, color=[COLORS[key] for key in ordered["technology"]])
    axes[1].axvline(0.0, color="black", linewidth=0.6)
    axes[1].set_xlabel("Emissions contribution (Mt/year)")
    axes[1].set_title("Positive: lower emissions")
    for axis in axes:
        axis.grid(True, axis="x", linewidth=0.3)
    figure.suptitle(f"{year} average contribution of making each technology available", fontsize=12)
    figure.tight_layout()
    _save(figure, f"figure_contributions_{year}.png")


def _marginal_spread(marginals: pd.DataFrame, year: int) -> None:
    """The removal-order results that are averaged for each technology."""
    figure, axes = plt.subplots(1, 2, figsize=(11.2, 4.8))
    positions = {key: index for index, key in enumerate(TECHNOLOGIES)}
    for row in marginals.itertuples(index=False):
        place = positions[row.technology]
        axes[0].scatter(place, row.delta_cost / 1e9, color=COLORS[row.technology], s=28, zorder=3)
        axes[1].scatter(place, row.delta_emissions_t / 1e6, color=COLORS[row.technology], s=28, zorder=3)
    means = marginals.groupby("technology")[["delta_cost", "delta_emissions_t"]].mean()
    for key, place in positions.items():
        if key not in means.index:
            continue
        axes[0].hlines(means.at[key, "delta_cost"] / 1e9, place - 0.28, place + 0.28, color="black", linewidth=1.4, zorder=4)
        axes[1].hlines(means.at[key, "delta_emissions_t"] / 1e6, place - 0.28, place + 0.28, color="black", linewidth=1.4, zorder=4)
    for axis, ylabel in (
        (axes[0], "Cost change from removing it (billion EUR/year)"),
        (axes[1], "Emissions change from removing it (Mt/year)"),
    ):
        axis.axhline(0.0, color="black", linewidth=0.5)
        axis.set_xticks(range(len(TECHNOLOGIES)))
        axis.set_xticklabels([_SHORT[key] for key in TECHNOLOGIES], rotation=20, ha="right")
        axis.set_ylabel(ylabel)
        axis.grid(True, axis="y", linewidth=0.3)
    figure.suptitle(f"{year} marginal results and their average", fontsize=12)
    figure.tight_layout()
    _save(figure, f"figure_marginals_{year}.png")


def _additivity(frame: pd.DataFrame, year: int) -> None:
    """Each contribution is one step from the priced system to the fully restricted system."""
    chosen = frame.set_index("technology").loc[list(TECHNOLOGIES)]
    figure, axes = plt.subplots(1, 2, figsize=(11.2, 4.8))
    _waterfall(axes[0], chosen["phi_cost"] / 1e9, "Cost (billion EUR/year)")
    _waterfall(axes[1], chosen["phi_emissions_t"] / 1e6, "Emissions (Mt/year)")
    figure.suptitle(
        f"{year} contributions add up to the fully restricted system minus the priced system",
        fontsize=12,
    )
    figure.tight_layout()
    _save(figure, f"figure_additivity_{year}.png")


def _contribution_horizons(frame: pd.DataFrame) -> None:
    years = [int(year) for year in frame["year"].drop_duplicates()]
    figure, axes = plt.subplots(1, 2, figsize=(11.2, 5.0))
    width = 0.8 / max(len(years), 1)
    for index, year in enumerate(years):
        chosen = frame.loc[frame["year"] == year].drop_duplicates("technology").set_index("technology")
        shift = (index - (len(years) - 1) / 2) * width
        positions = [place + shift for place in range(len(TECHNOLOGIES))]
        cost = [float(chosen.at[key, "phi_cost"]) / 1e9 if key in chosen.index else float("nan") for key in TECHNOLOGIES]
        emissions = [float(chosen.at[key, "phi_emissions_t"]) / 1e6 if key in chosen.index else float("nan") for key in TECHNOLOGIES]
        axes[0].bar(positions, cost, width=width * 0.9, label=str(year))
        axes[1].bar(positions, emissions, width=width * 0.9, label=str(year))
    for axis, ylabel in (
        (axes[0], "Cost contribution (billion EUR/year)"),
        (axes[1], "Emissions contribution (Mt/year)"),
    ):
        axis.axhline(0.0, color="black", linewidth=0.6)
        axis.set_xticks(range(len(TECHNOLOGIES)))
        axis.set_xticklabels([_SHORT[key] for key in TECHNOLOGIES], rotation=20, ha="right")
        axis.set_ylabel(ylabel)
        axis.grid(True, axis="y", linewidth=0.3)
        axis.legend(frameon=False, fontsize=8)
    figure.suptitle("Average contributions by planning year", fontsize=12)
    figure.tight_layout()
    _save(figure, "figure_contribution_horizons.png")


def _waterfall(axis, values: pd.Series, ylabel: str) -> None:
    running = 0.0
    for index, (technology, value) in enumerate(values.items()):
        amount = float(value)
        axis.bar(index, amount, bottom=running, color=COLORS[str(technology)], width=0.72)
        running += amount
    axis.bar(len(values), running, color="#4d4d4d", width=0.72)
    axis.axhline(0.0, color="black", linewidth=0.6)
    axis.set_xticks(range(len(values) + 1))
    axis.set_xticklabels([_SHORT[key] for key in values.index] + ["Total"], rotation=20, ha="right")
    axis.set_ylabel(ylabel)
    axis.grid(True, axis="y", linewidth=0.3)


def _box(axis, left: float, bottom: float, width: float, height: float, text: str, color: str) -> None:
    axis.add_patch(
        FancyBboxPatch(
            (left, bottom),
            width,
            height,
            boxstyle="round,pad=0.04,rounding_size=0.12",
            facecolor=color,
            edgecolor="#444444",
            linewidth=0.8,
        )
    )
    axis.text(left + width / 2, bottom + height / 2, text, ha="center", va="center", fontsize=8.5)


def _save(figure, name: str) -> None:
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    figure.savefig(FIGURE_DIR / name, dpi=150, bbox_inches="tight")
    plt.close(figure)
