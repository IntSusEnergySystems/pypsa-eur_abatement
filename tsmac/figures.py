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

from tmac.colors import TECHNOLOGY_COLORS
from tsmac.common import TECHNOLOGIES

_COLORS = {item["technology"]: TECHNOLOGY_COLORS[item["technology"]] for item in TECHNOLOGIES}


def _finish(figure, path: Path, bottom: float = 0.0) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.tight_layout(rect=(0, bottom, 1, 1))
    figure.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(figure)


def _benchmark_caption(frame: pd.DataFrame) -> str:
    """Name the benchmark used for each technology."""
    chosen = frame.drop_duplicates("technology")
    parts = [f"{row.label}: {row.fossil}" for row in chosen.itertuples(index=False)]
    lines = ["; ".join(parts[index : index + 4]) for index in range(0, len(parts), 4)]
    return "Benchmark used for each technology — " + "\n".join(lines)


def figure_year(frame: pd.DataFrame, year: int, path: Path) -> None:
    """One bar per technology. A negative cost is a saving against the benchmark."""
    ordered = frame.sort_values("abatement_eur_per_t", kind="mergesort")
    labels = [row.label for row in ordered.itertuples(index=False)]
    figure, axis = plt.subplots(figsize=(10.0, 7.2))
    axis.barh(
        labels,
        ordered["abatement_eur_per_t"],
        color=[_COLORS[item] for item in ordered["technology"]],
    )
    axis.axvline(0.0, color="black", linewidth=0.6)
    axis.set_xlabel("Abatement cost (EUR/t)")
    axis.set_title(f"{year} technology-specific abatement cost")
    axis.grid(True, axis="x", linewidth=0.3)
    figure.text(0.01, 0.01, _benchmark_caption(ordered), fontsize=7.5, ha="left", va="bottom")
    _finish(figure, path, bottom=0.12)


def figure_horizons(frame: pd.DataFrame, path: Path) -> None:
    """Every study technology across the solved priced years."""
    years = list(dict.fromkeys(frame["year"]))
    technologies = [item for item in _COLORS if item in set(frame["technology"])]
    figure, axis = plt.subplots(figsize=(12.0, 6.4))
    width = 0.8 / max(len(technologies), 1)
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
    axis.legend(fontsize=7, frameon=False, ncol=4)
    figure.text(0.01, 0.01, _benchmark_caption(frame), fontsize=7.5, ha="left", va="bottom")
    _finish(figure, path, bottom=0.14)
