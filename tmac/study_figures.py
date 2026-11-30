# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""MACC-style study figures for one TMAC planning year.

The priced run is the baseline. Each exclusion is one bar or one point.
Supply, consumption and system-cost charts include the constrained
reference and the priced run. Figure 9 compares those two only. Figures
are written as soon as the year's priced run exists, and again as each
exclusion finishes.
"""

from __future__ import annotations

import math

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd
import pypsa

from macc.postprocessing.reference import SERIES_LABELS, scenario_metrics
from tmac.common import (
    EXCLUSIONS,
    RESULTS_DIR,
    priced_name,
    reference_name,
    scenario_path,
    solved_network_path,
)
from tmac.metrics import annual_co2_tonnes, resource_cost

FIGURE_DIR = RESULTS_DIR / "figures"

_LABELS = {
    "REF": "Reference",
    "PRICE": "Priced",
    **{label: title for _key, label, title in EXCLUSIONS},
}
_COLORS = {
    "REF": "#4d4d4d",
    "PRICE": "#4C78A8",
    "NO-SOLAR": "#eeca3b",
    "NO-ONWIND": "#54a24b",
    "NO-OFFWIND": "#88d27a",
    "NO-NUCLEAR": "#6b3fa0",
    "NO-BATTERIES": "#ff9da6",
    "NO-ELECTROLYSIS": "#17becf",
    "NO-RENOVATION": "#e45756",
}
_ORDER = ["REF", "PRICE", *[label for _key, label, _title in EXCLUSIONS]]
_INVESTMENT = (
    "Solar",
    "Onshore wind",
    "Offshore wind",
    "Nuclear",
    "Battery",
    "Electrolysis",
    "Hydrogen",
    "Retrofitting",
    "Coal",
    "Gas",
    "Gas plants",
    "Hydro",
    "Heat pumps",
    "Networks",
    "Biomass",
    "Oil",
    "Other",
)
_INVESTMENT_COLORS = {
    "Solar": "#eeca3b",
    "Onshore wind": "#54a24b",
    "Offshore wind": "#88d27a",
    "Nuclear": "#6b3fa0",
    "Battery": "#ff9da6",
    "Electrolysis": "#17becf",
    "Hydrogen": "#86bcb6",
    "Retrofitting": "#e45756",
    "Coal": "#4d4d4d",
    "Gas": "#f58518",
    "Gas plants": "#f58518",
    "Hydro": "#4c78a8",
    "Heat pumps": "#bab0ac",
    "Networks": "#4c78a8",
    "Biomass": "#6b8f71",
    "Oil": "#9c755f",
    "Other": "#c7c7c7",
}

SERIES_LABELS.update(_LABELS)


def _scenarios(year: int) -> list[tuple[str, str]]:
    names = [( "REF", reference_name(year)), ("PRICE", priced_name(year))]
    names.extend((label, f"{year}-{label}") for _key, label, _title in EXCLUSIONS)
    return [(step, name) for step, name in names if solved_network_path(name).exists()]


def collect(year: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Metric rows and one cost/emissions row per solved run."""
    frames = []
    summary = []
    priced_emissions = None
    for step, name in _scenarios(year):
        network = pypsa.Network(solved_network_path(name))
        emissions = annual_co2_tonnes(network)
        cost = resource_cost(network)
        if step == "PRICE":
            priced_emissions = emissions
        reduction = 0.0 if priced_emissions in (None, 0) else (emissions - priced_emissions) / priced_emissions
        frames.append(scenario_metrics(network, year, step, reduction))
        summary.append({"step": step, "emissions": emissions, "cost": cost})
        print(f"Read {name}", flush=True)
    return pd.concat(frames, ignore_index=True), pd.DataFrame(summary)


def _present(frame: pd.DataFrame, year: int) -> list[str]:
    found = set(frame.loc[frame["year"] == year, "step"])
    return [step for step in _ORDER if step in found]


def _bars(axis, frame: pd.DataFrame, year: int, group: str, unit: str) -> None:
    subset = frame.loc[(frame["year"] == year) & (frame["group"] == group)]
    if subset.empty:
        axis.set_axis_off()
        return
    items = list(dict.fromkeys(subset["item"]))
    steps = _present(subset, year)
    width = 0.82 / max(len(steps), 1)
    for index, step in enumerate(steps):
        chosen = subset.loc[subset["step"] == step].drop_duplicates("item").set_index("item")
        values = [float(chosen.at[item, "value"]) if item in chosen.index else 0.0 for item in items]
        positions = [place + (index - (len(steps) - 1) / 2) * width for place in range(len(items))]
        axis.bar(positions, values, width=width * 0.92, label=_LABELS[step], color=_COLORS[step])
    axis.set_xticks(list(range(len(items))))
    axis.set_xticklabels(items, rotation=40, ha="right")
    axis.set_ylabel(unit)
    axis.axhline(0.0, color="black", linewidth=0.4)


def _legend(figure, axis, ncol: int) -> None:
    handles, labels = axis.get_legend_handles_labels()
    if not handles:
        return
    figure.legend(
        handles,
        labels,
        loc="lower center",
        ncol=ncol,
        bbox_to_anchor=(0.5, 1.02),
        frameon=False,
        fontsize=8,
    )


def _save(figure, name: str) -> None:
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    figure.savefig(FIGURE_DIR / name, dpi=150, bbox_inches="tight")
    plt.close(figure)


def figure_supply(frame: pd.DataFrame, year: int) -> None:
    panels = (("capacity", "GW", "Capacity"), ("generation", "TWh", "Electricity generation"), ("emissions", "Mt CO2", "CO2"))
    figure, axes = plt.subplots(3, 1, figsize=(14, 12))
    for axis, (group, unit, title) in zip(axes, panels):
        _bars(axis, frame, year, group, unit)
        axis.set_title(title)
    _legend(figure, axes[0], ncol=3)
    figure.suptitle(f"{year} supply", fontsize=12, y=1.18)
    figure.tight_layout()
    _save(figure, f"figure1_supply_{year}.png")


def figure_consumption(frame: pd.DataFrame, year: int) -> None:
    figure, axis = plt.subplots(figsize=(11, 5.2))
    _bars(axis, frame, year, "consumption", "TWh")
    axis.set_title("Final energy consumption")
    _legend(figure, axis, ncol=3)
    figure.suptitle(f"{year} sectoral consumption", fontsize=12, y=1.22)
    figure.tight_layout()
    _save(figure, f"figure2_consumption_{year}.png")


def figure_reference(frame: pd.DataFrame, year: int) -> None:
    kept = frame.loc[frame["step"].isin(["REF", "PRICE"])]
    panels = (
        ("capacity", "GW", "Capacity"),
        ("generation", "TWh", "Electricity generation"),
        ("emissions", "Mt CO2", "CO2"),
        ("consumption", "TWh", "Final energy consumption"),
    )
    figure, axes = plt.subplots(2, 2, figsize=(14, 10))
    for axis, (group, unit, title) in zip(axes.ravel(), panels):
        _bars(axis, kept, year, group, unit)
        axis.set_title(title)
    _legend(figure, axes[0, 0], ncol=2)
    figure.suptitle(f"{year} reference and priced system", fontsize=12, y=1.06)
    figure.tight_layout()
    _save(figure, f"figure9_priced_reference_{year}.png")


def _carbon_price(year: int) -> float | None:
    path = scenario_path(year)
    if not path.exists():
        return None
    import yaml

    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    price = ((data.get(priced_name(year)) or {}).get("tmac") or {}).get("co2_price")
    if price is None:
        return None
    return float(price)


def figure_shadow(summary: pd.DataFrame, year: int) -> None:
    if summary.empty or "PRICE" not in set(summary["step"]):
        return
    base = summary.loc[summary["step"] == "PRICE"].iloc[0]
    rows = []
    for row in summary.itertuples(index=False):
        if row.step in {"REF", "PRICE"}:
            continue
        delta_e = float(row.emissions) - float(base.emissions)
        if delta_e == 0:
            continue
        rows.append(
            {
                "step": row.step,
                "mac": (float(base.cost) - float(row.cost)) / delta_e,
                "reduction": delta_e / 1e6,
            }
        )
    if not rows:
        return
    ordered = pd.DataFrame(rows).sort_values("mac")
    figure, axis = plt.subplots(figsize=(10, 5.4))
    axis.bar(
        range(len(ordered)),
        ordered["mac"],
        color=[_COLORS[step] for step in ordered["step"]],
    )
    price = _carbon_price(year)
    if price is not None:
        axis.axhline(price, color="#c23b22", linewidth=1.4, label=f"CO2 price ({price:.4g} EUR/t)")
        axis.legend(fontsize=8, frameon=False, loc="upper left", bbox_to_anchor=(1.02, 1))
    axis.axhline(0.0, color="black", linewidth=0.6)
    axis.set_xticks(range(len(ordered)))
    axis.set_xticklabels([_LABELS[step] for step in ordered["step"]], rotation=25, ha="right")
    axis.set_ylabel("EUR/t CO2")
    axis.grid(True, axis="y", linewidth=0.3)
    figure.suptitle(f"{year} technology abatement cost and CO2 price", fontsize=12)
    figure.tight_layout()
    _save(figure, f"figure3_tmac_shadow_{year}.png")


def figure_technology(frame: pd.DataFrame, year: int) -> None:
    panels = (
        ("capacity", "Installed capacity (GW)", "Capacity"),
        ("generation", "Annual generation (TWh)", "Generation"),
        ("fossil", "Fossil fuel consumption (TWh)", "Fossil fuel"),
        ("electrolyser", "Electrolyser capacity (GW)", "Electrolysis"),
        ("storage", "Storage capacity (GWh)", "Storage"),
        ("investment", "Annual investment (M€/year)", "Investment"),
        ("operating", "Fuel and operating costs (M€/year)", "Fuel and operation"),
    )
    steps = _present(frame, year)
    figure, axes = plt.subplots(4, 2, figsize=(14, 16))
    flat = list(axes.ravel())
    for axis, (group, ylabel, title) in zip(flat, panels):
        subset = frame.loc[(frame["year"] == year) & (frame["group"] == group) & frame["step"].isin(steps)]
        for item in list(dict.fromkeys(subset["item"])):
            chosen = subset.loc[subset["item"] == item].drop_duplicates("step").set_index("step")
            values = [float(chosen.at[step, "value"]) if step in chosen.index else math.nan for step in steps]
            if pd.Series(values).abs().sum() < 1e-6:
                continue
            axis.plot(range(len(steps)), values, marker="o", linewidth=1.2, label=item)
        axis.set_xticks(range(len(steps)))
        axis.set_xticklabels([_LABELS[step] for step in steps], rotation=30, ha="right")
        axis.set_title(title)
        axis.set_ylabel(ylabel)
        axis.grid(True, linewidth=0.3)
        if axis.get_legend_handles_labels()[0]:
            axis.legend(fontsize=7, loc="best")
    flat[-1].set_axis_off()
    figure.suptitle(f"{year} technology impacts", fontsize=13)
    figure.tight_layout(rect=(0, 0, 1, 0.97))
    _save(figure, f"figure4_technology_{year}.png")


def _delta(frame: pd.DataFrame, year: int, group: str, step: str, baseline: str) -> pd.Series:
    subset = frame.loc[(frame["year"] == year) & (frame["group"] == group)]
    base = subset.loc[subset["step"] == baseline].drop_duplicates("item").set_index("item")["value"]
    chosen = subset.loc[subset["step"] == step].drop_duplicates("item").set_index("item")["value"]
    items = sorted(set(base.index).union(chosen.index))
    return pd.Series(
        {item: float(chosen.get(item, 0.0)) - float(base.get(item, 0.0)) for item in items}
    )


def figure_investment(frame: pd.DataFrame, year: int) -> None:
    steps = [step for step in _present(frame, year) if step != "PRICE"]
    if not steps or "PRICE" not in _present(frame, year):
        return
    figure, axis = plt.subplots(figsize=(12, 6.2))
    above = {step: 0.0 for step in steps}
    below = {step: 0.0 for step in steps}
    used = []
    for technology in _INVESTMENT:
        heights = []
        bottoms = []
        active = False
        for step in steps:
            delta = float(_delta(frame, year, "investment", step, "PRICE").get(technology, 0.0)) / 1e3
            if abs(delta) > 0.05:
                active = True
            if delta >= 0:
                bottoms.append(above[step])
                above[step] += delta
            else:
                bottoms.append(below[step])
                below[step] += delta
            heights.append(delta)
        if not active:
            continue
        used.append(technology)
        axis.bar(range(len(steps)), heights, bottom=bottoms, color=_INVESTMENT_COLORS[technology], label=technology)
    axis.set_xticks(range(len(steps)))
    axis.set_xticklabels([_LABELS[step] for step in steps], rotation=25, ha="right")
    axis.axhline(0.0, color="black", linewidth=0.8)
    axis.set_ylabel("Investment change vs priced system (billion EUR/year)")
    axis.grid(True, axis="y", linewidth=0.3)
    axis.legend(fontsize=7, ncol=4, frameon=False, loc="lower center", bbox_to_anchor=(0.5, 1.02))
    figure.suptitle(f"{year} investment change versus the priced system", fontsize=13, y=1.16)
    figure.tight_layout()
    _save(figure, f"figure5_investment_{year}.png")


def figure_system_cost(summary: pd.DataFrame, year: int) -> None:
    if summary.empty:
        return
    steps = [step for step in _ORDER if step in set(summary["step"])]
    ordered = summary.drop_duplicates("step").set_index("step").loc[steps]
    figure, axis = plt.subplots(figsize=(10, 5.2))
    axis.bar(range(len(steps)), ordered["cost"] / 1e9, color=[_COLORS[step] for step in steps])
    axis.set_xticks(range(len(steps)))
    axis.set_xticklabels([_LABELS[step] for step in steps], rotation=25, ha="right")
    axis.set_ylabel("Total system cost (billion EUR/year)")
    axis.grid(True, axis="y", linewidth=0.3)
    figure.suptitle(f"{year} total system cost", fontsize=12)
    figure.tight_layout()
    _save(figure, f"figure6_system_cost_{year}.png")


def _cost_on_mac(frame, summary, year: int, group: str, ylabel: str, filename: str) -> None:
    if summary.empty or "PRICE" not in set(summary["step"]):
        return
    base = summary.loc[summary["step"] == "PRICE"].iloc[0]
    rows = []
    for row in summary.itertuples(index=False):
        if row.step in {"REF", "PRICE"}:
            continue
        delta_e = float(row.emissions) - float(base.emissions)
        if delta_e == 0:
            continue
        change = float(_delta(frame, year, group, row.step, "PRICE").sum()) / 1e3
        rows.append(
            {
                "step": row.step,
                "mac": (float(base.cost) - float(row.cost)) / delta_e,
                "emissions": float(row.emissions) / 1e6,
                "change": change,
            }
        )
    if not rows:
        return
    ordered = pd.DataFrame(rows).sort_values("mac")
    figure, axis = plt.subplots(figsize=(10, 5.6))
    axis.plot(ordered["mac"], ordered["emissions"], color="black", marker="o")
    for row in ordered.itertuples(index=False):
        axis.annotate(_LABELS[row.step], (row.mac, row.emissions), textcoords="offset points", xytext=(4, 6), fontsize=7)
    axis.set_xlabel("Abatement cost (EUR/t CO2)")
    axis.set_ylabel("CO2 emissions (Mt/year)")
    axis.grid(True, linewidth=0.3)
    other = axis.twinx()
    other.plot(ordered["mac"], ordered["change"], color="#c23b22", marker="s")
    other.set_ylabel(ylabel, color="#c23b22")
    other.axhline(0.0, color="#c23b22", linewidth=0.4, linestyle=":")
    figure.suptitle(f"{year} emissions and {ylabel.split('(')[0].strip().lower()}", fontsize=12)
    figure.tight_layout()
    _save(figure, filename)


def write_year(year: int) -> None:
    """Write the study figures for one year from the networks solved so far."""
    if not solved_network_path(priced_name(year)).exists():
        print(f"Leave {year} figures out: the priced reference is not solved.", flush=True)
        return
    frame, summary = collect(year)
    figure_supply(frame, year)
    figure_consumption(frame, year)
    figure_shadow(summary, year)
    figure_technology(frame, year)
    figure_investment(frame, year)
    figure_system_cost(summary, year)
    _cost_on_mac(
        frame,
        summary,
        year,
        "investment",
        "Investment change vs priced system (billion EUR/year)",
        f"figure7_technology_macc_{year}.png",
    )
    _cost_on_mac(
        frame,
        summary,
        year,
        "operating",
        "Operating-cost change vs priced system (billion EUR/year)",
        f"figure8_operating_macc_{year}.png",
    )
    figure_reference(frame, year)
    print(f"Wrote TMAC study figures for {year} in {FIGURE_DIR}.", flush=True)


def main() -> None:
    import argparse

    from tmac.common import YEARS

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--year", type=int, action="append")
    args = parser.parse_args()
    for year in args.year or list(YEARS):
        write_year(year)


if __name__ == "__main__":
    main()
