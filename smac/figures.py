# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Shapley abatement-cost charts. These files live under smac/results."""

from __future__ import annotations

import textwrap

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
import pandas as pd

from smac.common import LABELS, RESULTS_DIR, TECHNOLOGIES
from smac.permutations import removal_orders
from smac.colors import TECHNOLOGY_COLORS as COLORS

FIGURE_DIR = RESULTS_DIR / "figures"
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
    "dac": "DAC",
    "beccs": "BECCS",
    "efficiency": "Efficiency",
    "industry": "Industry",
    "ev": "EVs",
}


def figure_method() -> None:
    """The removal path, the two averages, and where each coalition comes from."""
    figure, axis = plt.subplots(figsize=(11.2, 6.4))
    axis.set_axis_off()
    axis.set_xlim(0, 12)
    axis.set_ylim(0, 10)
    steps = (
        (0.3, "All sixteen\navailable"),
        (3.3, "Fifteen\navailable"),
        (6.3, "Fewer still\navailable"),
        (9.3, "None of the sixteen\navailable"),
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
    _box(axis, 0.3, 4.15, 3.6, 1.7, "φC\naverage of the sixteen ΔC\npositive: lower resource cost", "#f7e7c1")
    _box(axis, 4.2, 4.15, 3.6, 1.7, "φE\naverage of the sixteen ΔE\npositive: lower emissions", "#d9ead3")
    _box(axis, 8.1, 4.15, 3.6, 1.7, "Abatement cost\n−φC / φE\nnegative: cuts emissions\nand saves cost", "#d6e3f0")
    _box(axis, 0.3, 0.85, 3.6, 1.9, "Nothing frozen\nTMAC priced run\nread, not solved again", "#eeeeee")
    _box(axis, 4.2, 0.85, 3.6, 1.9, "One technology frozen\nTMAC exclusion\nread, not solved again", "#eeeeee")
    _box(axis, 8.1, 0.85, 3.6, 1.9, "Two or more frozen\nSMAC solve\nnew investment only", "#eeeeee")
    figure.suptitle("Shapley abatement cost: one removal order, then the average of sixteen", fontsize=13)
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
            axis.text(
                column + 0.5,
                row + 0.5,
                _SHORT[technology],
                ha="center",
                va="center",
                fontsize=6.5,
                color=_ink(COLORS[technology]),
            )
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


def figure_reference_priced(frame: pd.DataFrame, year: int) -> None:
    """Cost, emissions, served demand and the two carbon prices for one year."""
    from smac.colors import color

    order = ["Reference", "Priced"]
    work = frame.set_index("system").loc[order]
    figure, axes = plt.subplots(2, 2, figsize=(11.4, 7.8))
    figure.set_layout_engine("none")
    system_colors = [color("REF"), color("PRICE")]
    positions = [0, 1]

    cost = axes[0, 0]
    capital = work["capital_bn"].to_numpy(dtype=float)
    operating = work["operating_bn"].to_numpy(dtype=float)
    cost.bar(positions, capital, color="#4d4d4d", width=0.62, label="Capital")
    cost.bar(positions, operating, bottom=capital, color="#bdbdbd", width=0.62, label="Operating")
    for place, total in zip(positions, capital + operating):
        cost.text(place, total, f"{total:.0f}", ha="center", va="bottom", fontsize=8)
    cost.set_xticks(positions, order)
    cost.set_ylabel("Billion EUR/year")
    cost.set_title("Annual cost")
    cost.legend(frameon=False, fontsize=8)
    cost.grid(True, axis="y", linewidth=0.3)

    emissions = axes[0, 1]
    emission_values = work["emissions_mt"].astype(float)
    emissions.bar(positions, emission_values, color=system_colors, width=0.62)
    emission_text = ".3f" if float(emission_values.max()) < 1.0 else ".0f"
    for place, value in zip(positions, emission_values):
        emissions.text(place, value, f"{value:{emission_text}}", ha="center", va="bottom", fontsize=8)
    emissions.set_xticks(positions, order)
    emissions.set_ylabel("Mt/year")
    emissions.set_title("CO2 emissions")
    emissions.grid(True, axis="y", linewidth=0.3)

    demand = axes[1, 0]
    columns = ["industry_twh", "buildings_twh", "transport_twh", "aviation_twh", "shipping_twh"]
    labels = ["Industry", "Buildings", "Transport", "Aviation", "Shipping"]
    places = list(range(len(columns)))
    demand.bar(
        [place - 0.18 for place in places],
        work.loc["Reference", columns].astype(float),
        width=0.36,
        color=system_colors[0],
        label="Reference",
    )
    demand.bar(
        [place + 0.18 for place in places],
        work.loc["Priced", columns].astype(float),
        width=0.36,
        color=system_colors[1],
        label="Priced",
    )
    demand.set_xticks(places, labels, rotation=15, ha="right")
    demand.set_ylabel("TWh/year")
    demand.set_title("Energy demand served")
    demand.legend(frameon=False, fontsize=8)
    demand.grid(True, axis="y", linewidth=0.3)

    prices = axes[1, 1]
    shadow = float(work["shadow_eur_per_t"].iloc[0])
    carbon = float(work["carbon_price_eur_per_t"].iloc[0])
    prices.bar(positions, [shadow, carbon], color=system_colors, width=0.62)
    for place, value in zip(positions, (shadow, carbon)):
        prices.text(place, value, f"{value:.1f}", ha="center", va="bottom", fontsize=8)
    prices.set_xticks(positions, ["Reference\nshadow price", "Priced system\ncarbon price"])
    prices.set_ylabel("EUR/t")
    prices.set_title("Carbon price")
    prices.grid(True, axis="y", linewidth=0.3)

    figure.suptitle(f"{year} reference and priced system", fontsize=13)
    figure.text(
        0.01,
        0.01,
        "Annual cost is capital plus operation and excludes the carbon payment. "
        "Demand is energy served after load shedding. Buildings covers residential and tertiary energy. "
        "Aviation and shipping are the international fuel demands. "
        "The shadow price is the dual of the reference CO2 budget. "
        "The priced system has no CO2 budget and is charged the carbon price shown.",
        fontsize=7.5,
        ha="left",
        va="bottom",
    )
    figure.subplots_adjust(left=0.07, right=0.98, bottom=0.16, top=0.90, hspace=0.42, wspace=0.28)
    _save(figure, f"figure_reference_priced_{year}.png")


def figure_year(frame: pd.DataFrame, year: int) -> None:
    """Abatement cost, the two contributions, every removal-order marginal, and their sum."""
    _abatement_bars(frame, year)
    figure_macc_blocks(frame, year)
    _contribution_bars(frame, year)
    marginals = frame.attrs.get("marginals")
    if isinstance(marginals, pd.DataFrame) and not marginals.empty:
        _marginal_spread(marginals, year)
    _additivity(frame, year)


def figure_horizons(frame: pd.DataFrame) -> None:
    """Grouped bars of the Shapley abatement cost across the solved years."""
    years = [int(year) for year in frame["year"].drop_duplicates()]
    technologies = list(TECHNOLOGIES)
    labels = [LABELS[key] for key in technologies]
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


def _macc_steps(frame: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """Steps of the curve, cheapest first. A negative emissions contribution is not abatement."""
    work = frame.dropna(subset=["abatement_eur_per_t", "phi_emissions_t"]).copy()
    kept = work.loc[work["phi_emissions_t"] > 0].sort_values("abatement_eur_per_t", kind="mergesort")
    kept = kept.reset_index(drop=True)
    kept["width_mt"] = kept["phi_emissions_t"] / 1e6
    kept["left_mt"] = kept["width_mt"].cumsum() - kept["width_mt"]
    skipped = [
        f"{row.label} ({row.phi_emissions_t / 1e6:.1f} Mt/year)"
        for row in work.loc[work["phi_emissions_t"] <= 0].itertuples(index=False)
    ]
    return kept, skipped


def _macc_note(skipped: list[str], outside: bool) -> str:
    text = (
        "Width is φ^E, the emissions avoided. Height is −φ^C / φ^E. "
        "Bars run from the lowest cost to the highest. Below zero, resource cost falls as well."
    )
    if outside:
        text += " The scale uses steps of at least 1 Mt/year. A thinner step outside that scale is labelled with its cost."
    if skipped:
        text += " Omitted because they raise emissions: " + "; ".join(skipped) + "."
    return "\n".join(textwrap.wrap(text, width=125))


def _bulk_limits(kept: pd.DataFrame) -> tuple[float, float, bool]:
    """Vertical scale from the steps that avoid at least 1 Mt/year."""
    bulk = kept.loc[kept["width_mt"] >= 1.0, "abatement_eur_per_t"]
    costs = bulk if not bulk.empty else kept["abatement_eur_per_t"]
    low = min(0.0, float(costs.min()))
    high = max(0.0, float(costs.max()))
    span = max(high - low, 1.0)
    outside = bool((kept["width_mt"] < 1.0).any() and (
        (kept["abatement_eur_per_t"] < low).any() or (kept["abatement_eur_per_t"] > high).any()
    ))
    return low - 0.08 * span, high + 0.08 * span, outside


def _label_lanes(centres: list[float], gap: float) -> list[int]:
    """Put nearby names on different rows so the rotated labels stay apart."""
    lanes: list[int] = []
    taken: list[tuple[float, int]] = []
    for centre in centres:
        lane = 0
        while any(abs(centre - other) < gap and other_lane == lane for other, other_lane in taken):
            lane += 1
        taken.append((centre, lane))
        lanes.append(lane)
    return lanes


def _ink(hex_color: str) -> str:
    red, green, blue = (int(hex_color[index : index + 2], 16) for index in (1, 3, 5))
    return "#111111" if 0.299 * red + 0.587 * green + 0.114 * blue > 160 else "white"


def _draw_macc_bars(axis, kept: pd.DataFrame) -> None:
    for row in kept.itertuples(index=False):
        axis.bar(
            row.left_mt,
            row.abatement_eur_per_t,
            width=row.width_mt,
            align="edge",
            color=COLORS[row.technology],
            edgecolor="white",
            linewidth=0.6,
        )
    axis.axhline(0.0, color="black", linewidth=0.8)
    total = float(kept["width_mt"].sum())
    axis.set_xlim(0.0, total * 1.02 if total else 1.0)
    axis.set_xlabel("Cumulative emissions reduction (Mt/year)")
    axis.set_ylabel("Shapley abatement cost (EUR/t)")
    axis.grid(True, axis="y", linewidth=0.3)


def _step_name(row, low: float, high: float) -> str:
    cost = float(row.abatement_eur_per_t)
    if row.width_mt < 1.0 and (cost < low or cost > high):
        return f"{row.label} ({cost:.0f} EUR/t)"
    return str(row.label)


def figure_macc_blocks(frame: pd.DataFrame, year: int) -> None:
    """Coloured blocks. Wide steps are named inside the block."""
    kept, skipped = _macc_steps(frame)
    if kept.empty:
        return
    data_low, data_high, outside = _bulk_limits(kept)
    data_span = max(data_high - data_low, 1.0)
    figure, axis = plt.subplots(figsize=(11.6, 7.2))
    figure.set_layout_engine("none")
    _draw_macc_bars(axis, kept)
    axis.set_ylim(data_low, data_high + 0.38 * data_span)
    total = float(kept["width_mt"].sum())
    centres = [row.left_mt + row.width_mt / 2.0 for row in kept.itertuples(index=False)]
    outside_rows = []
    above_rows = []
    for row, centre in zip(kept.itertuples(index=False), centres):
        height = float(row.abatement_eur_per_t)
        wide = row.width_mt >= max(18.0, 0.07 * total)
        inside_scale = data_low < height < data_high
        tall = abs(height) >= 0.16 * data_span and inside_scale
        if wide and tall:
            axis.text(
                centre,
                height / 2.0,
                row.label,
                ha="center",
                va="center",
                fontsize=8,
                color=_ink(COLORS[row.technology]),
            )
            continue
        if wide and inside_scale:
            above_rows.append((row, centre, height))
        else:
            outside_rows.append((row, centre, height))
    above_gap = max(70.0, 0.06 * total)
    for (row, centre, height), lane in zip(above_rows, _label_lanes([item[1] for item in above_rows], above_gap)):
        anchor = 0.0 if height < 0 else height
        axis.text(
            centre + lane * above_gap * 0.45,
            anchor + (0.03 + lane * 0.07) * data_span,
            row.label,
            ha="center",
            va="bottom",
            fontsize=7.5,
        )
    outside_gap = max(90.0, 0.08 * total)
    top = data_high + 0.30 * data_span
    for (row, centre, height), lane in zip(outside_rows, _label_lanes([item[1] for item in outside_rows], outside_gap)):
        axis.annotate(
            _step_name(row, data_low, data_high),
            xy=(centre, data_low if height < data_low else data_high if height > data_high else (0.0 if height < 0 else height)),
            xytext=(centre + lane * outside_gap * 0.35, top - lane * 0.07 * data_span),
            ha="left",
            va="bottom",
            fontsize=7.5,
            annotation_clip=False,
            arrowprops={"arrowstyle": "-", "color": "#555555", "lw": 0.6},
        )
    figure.suptitle(f"{year} Shapley abatement cost by emissions reduction", fontsize=13)
    figure.text(0.01, 0.012, _macc_note(skipped, outside), fontsize=7.5, ha="left", va="bottom")
    figure.subplots_adjust(left=0.10, right=0.98, bottom=0.22, top=0.90)
    _save(figure, f"figure_macc_blocks_{year}.png")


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
    ordered = frame.set_index("technology").reindex(list(TECHNOLOGIES)).reset_index()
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
    chosen = frame.set_index("technology").reindex(list(TECHNOLOGIES))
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
