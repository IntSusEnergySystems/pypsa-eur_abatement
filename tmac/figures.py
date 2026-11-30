# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Technology abatement charts.

Figure A draws each technology from the origin. The bar width is that
technology's own emissions reduction and the height is its marginal abatement
cost. Figure B places the same bars end to end, so the horizontal axis is the
cumulative reduction. Both sort from the lowest cost to the highest. Negative
costs are drawn below the axis.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

_COLORS = (
    "#4C78A8",
    "#F58518",
    "#54A24B",
    "#E45756",
    "#72B7B2",
    "#B279A2",
    "#FF9DA6",
)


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


def figure_a(frame: pd.DataFrame, year: int, path: Path) -> None:
    """Each bar starts at zero. Width is that technology's reduction."""
    ordered = _ordered(frame)
    figure, axis = plt.subplots(figsize=(8.0, 4.6))
    for position, row in enumerate(ordered.itertuples(index=False)):
        axis.bar(
            0.0,
            row.mac_eur_per_t,
            width=row.reduction_mt,
            align="edge",
            color=_COLORS[position % len(_COLORS)],
            alpha=0.8,
            label=row.label,
        )
    axis.set_xlabel("Emissions reduction attributable to the technology (Mt/year)")
    _style(axis, year, "Marginal abatement cost (EUR/t)")
    figure.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, dpi=150)
    plt.close(figure)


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
            color=_COLORS[position % len(_COLORS)],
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
    figure_a(frame, year, directory / f"figure_a_technology_mac_{year}.png")
    figure_b(frame, year, directory / f"figure_b_cumulative_mac_{year}.png")
