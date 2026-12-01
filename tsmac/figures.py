# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Charts of the technology-specific abatement cost."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

_COLORS = {
    "solar": "#eeca3b",
    "onwind": "#54a24b",
    "offwind": "#88d27a",
    "nuclear": "#6b3fa0",
    "electrolysis": "#17becf",
    "renovation": "#e45756",
}


def _finish(figure, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.tight_layout()
    figure.savefig(path, dpi=150)
    plt.close(figure)


def figure_year(frame: pd.DataFrame, year: int, path: Path) -> None:
    """One bar per technology. A negative cost is a saving against the fossil plant."""
    ordered = frame.sort_values("abatement_eur_per_t", kind="mergesort")
    figure, axis = plt.subplots(figsize=(8.0, 4.6))
    axis.barh(
        ordered["label"],
        ordered["abatement_eur_per_t"],
        color=[_COLORS[item] for item in ordered["technology"]],
    )
    axis.axvline(0.0, color="black", linewidth=0.6)
    axis.set_xlabel("Abatement cost (EUR/t)")
    axis.set_title(f"{year} technology-specific abatement cost")
    axis.grid(True, axis="x", linewidth=0.3)
    _finish(figure, path)


def figure_horizons(frame: pd.DataFrame, path: Path) -> None:
    """The same six technologies across the solved priced years."""
    years = list(dict.fromkeys(frame["year"]))
    technologies = [item for item in _COLORS if item in set(frame["technology"])]
    figure, axis = plt.subplots(figsize=(10.0, 5.2))
    width = 0.12
    for offset, technology in enumerate(technologies):
        chosen = frame.loc[frame["technology"] == technology].set_index("year")
        values = [float(chosen.at[year, "abatement_eur_per_t"]) if year in chosen.index else float("nan") for year in years]
        positions = [index + (offset - (len(technologies) - 1) / 2) * width for index in range(len(years))]
        label = chosen["label"].iloc[0] if len(chosen) else technology
        axis.bar(positions, values, width=width, color=_COLORS[technology], label=label)
    axis.axhline(0.0, color="black", linewidth=0.6)
    axis.set_xticks(range(len(years)))
    axis.set_xticklabels([str(year) for year in years])
    axis.set_ylabel("Abatement cost (EUR/t)")
    axis.set_title("Technology-specific abatement cost of the priced systems")
    axis.grid(True, axis="y", linewidth=0.3)
    axis.legend(fontsize=8, frameon=False, ncol=3)
    _finish(figure, path)
