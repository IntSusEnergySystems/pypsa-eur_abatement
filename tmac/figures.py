# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Technology abatement chart.

Figure B places each technology end to end, so the horizontal axis is the
cumulative emissions reduction. Bars are sorted from the lowest cost to the
highest. Negative costs are drawn below the axis.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from tmac.colors import color


def _ordered(frame: pd.DataFrame) -> pd.DataFrame:
    ordered = frame.copy()
    ordered["reduction_mt"] = ordered["delta_emissions_t"] / 1e6
    return ordered.sort_values("mac_eur_per_t", kind="mergesort").reset_index(drop=True)


def _style(axis, year: int, ylabel: str) -> None:
    axis.axhline(0.0, color="black", linewidth=0.6)
    axis.set_ylabel(ylabel)
    axis.set_title(str(year))
    axis.grid(True, axis="y", linewidth=0.3)
    axis.legend(frameon=False, fontsize=8)


def figure_b(frame: pd.DataFrame, year: int, path: Path) -> None:
    """Bars placed end to end. The horizontal axis is the running reduction."""
    ordered = _ordered(frame)
    figure, axis = plt.subplots(figsize=(8.0, 4.6))
    cursor = 0.0
    for position, row in enumerate(ordered.itertuples(index=False)):
        width = float(row.reduction_mt)
        left = cursor if width >= 0.0 else cursor + width
        axis.bar(
            left,
            row.mac_eur_per_t,
            width=abs(width),
            align="edge",
            color=color(row.technology),
            label=row.label,
        )
        cursor += width
    axis.set_xlabel("Cumulative emissions reduction (Mt/year)")
    _style(axis, year, "Marginal abatement cost (EUR/t)")
    figure.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, dpi=150)
    plt.close(figure)


def write_figures(frame: pd.DataFrame, year: int, directory: Path) -> None:
    figure_b(frame, year, directory / f"figure_b_cumulative_mac_{year}.png")
