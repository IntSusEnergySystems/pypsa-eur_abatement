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

from tmac.network_metrics import SERIES_LABELS, scenario_metrics
from tmac.wedges import (
    OPEX_COLORS,
    OPEX_ORDER,
    WEDGE_COLORS,
    WEDGE_ORDER,
    operating_groups as opex_by_group,
    wedge_name,
)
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
    "NO-TRANSMISSION": "#4c78a8",
    "NO-HYDROGEN": "#b279a2",
    "NO-CO2": "#f5627f",
    "NO-HEATPUMPS": "#f58518",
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


def _priced_link_co2(network) -> pd.Series:
    """Annual CO2 added to the atmosphere by link carrier, in Mt."""
    weight = network.snapshot_weightings["objective"]
    years = float(weight.sum()) / 8760.0
    table = network.links
    pieces = []
    for column in [item for item in table.columns if str(item).startswith("bus")]:
        port = "p" if column == "bus" else "p" + column[3:]
        flows = getattr(network.links_t, port, None)
        if flows is None or flows.empty:
            continue
        connected = [
            item
            for item in table.index[table[column].astype(str).eq("co2 atmosphere")]
            if item in flows.columns
        ]
        if not connected:
            continue
        annual = -(flows[connected].mul(weight, axis=0).sum() / years) / 1e6
        pieces.append(annual.groupby(table.loc[annual.index, "carrier"].astype(str)).sum())
    if not pieces:
        return pd.Series(dtype=float)
    grouped = pd.concat(pieces).groupby(level=0).sum()
    return grouped.groupby(grouped.index.map(wedge_name)).sum()


def _priced_power_generation(network) -> dict[str, float]:
    """Electricity from the four technologies that share the power-sector CO2 wedge."""
    weight = network.snapshot_weightings["objective"]
    years = float(weight.sum()) / 8760.0
    groups = {
        "Onshore wind": ("onwind",),
        "Solar": ("solar", "solar rooftop", "solar-hsat"),
        "Offshore wind": ("offwind-ac", "offwind-dc", "offwind-float"),
        "Nuclear": ("nuclear",),
    }
    produced = {}
    table = network.generators
    for label, carriers in groups.items():
        names = table.index[table["carrier"].astype(str).isin(carriers)]
        if len(names) == 0 or years <= 0.0:
            produced[label] = 0.0
            continue
        energy = network.generators_t.p.reindex(columns=names).fillna(0.0).mul(weight, axis=0).sum().sum()
        produced[label] = float(energy) / years / 1e6
    return produced


def _horizon_wedges(
    co2: dict[int, pd.Series],
    generation: dict[int, dict[str, float]],
    years: list[int],
    baseline_year: int,
) -> pd.DataFrame:
    """CO2 reduction from the first priced system, in Mt, by technology."""
    baseline = co2[baseline_year]
    rows = []
    for year in years:
        if year == baseline_year:
            for technology in WEDGE_ORDER:
                rows.append({"year": year, "technology": technology, "abatement_mt": 0.0})
            continue
        change = baseline.subtract(co2[year], fill_value=0.0)
        power = float(change.pop("Power")) if "Power" in change.index else 0.0
        extra = {
            name: max(0.0, generation[year].get(name, 0.0) - generation[baseline_year].get(name, 0.0))
            for name in ("Onshore wind", "Solar", "Offshore wind", "Nuclear")
        }
        extra_total = sum(extra.values())
        raw = {name: float(change.get(name, 0.0)) for name in WEDGE_ORDER}
        if extra_total > 0 and power > 0:
            for name, value in extra.items():
                raw[name] = raw.get(name, 0.0) + power * value / extra_total
        else:
            raw["Other"] = raw.get("Other", 0.0) + power
        total = sum(raw.values())
        positive = {name: value for name, value in raw.items() if value > 0.05}
        positive_total = sum(positive.values())
        bands = {}
        if total > 0 and positive_total > 0:
            if positive_total >= total:
                bands = {name: value * total / positive_total for name, value in positive.items()}
            else:
                bands = dict(positive)
                bands["Other"] = bands.get("Other", 0.0) + total - positive_total
        for technology in WEDGE_ORDER:
            rows.append({"year": year, "technology": technology, "abatement_mt": bands.get(technology, 0.0)})
    return pd.DataFrame(rows)


def _horizon_path(year: int):
    from tmac.common import HISTORIC_NAME, HISTORIC_YEAR

    if year == HISTORIC_YEAR:
        return solved_network_path(HISTORIC_NAME)
    return solved_network_path(priced_name(year))


def figure_priced_macc() -> None:
    """Emissions of 2030, 2040 and 2050 against the 2025 historic system.

    The 2025 run keeps today's capacity and has no CO2 limit. The abatement-cost
    charts place a later year at (C_year - C_2025) / (E_2025 - E_year) and leave
    2025 undrawn. The shadow-price charts use that year's reference CO2 price,
    with 2025 at zero. Each pair has one chart for added annual investment and
    one for the operating-cost change.
    """
    from tmac.common import HISTORIC_YEAR, YEARS
    from tmac.metrics import annual_co2_tonnes, resource_cost

    if not _horizon_path(HISTORIC_YEAR).exists():
        print(
            "Leave the priced-horizon chart out: the 2025 historic run is not solved.",
            flush=True,
        )
        return
    solved = [HISTORIC_YEAR]
    solved.extend(year for year in YEARS if solved_network_path(priced_name(year)).exists())
    if len(solved) < 2:
        print("Leave the priced-horizon chart out: a priced run after 2025 is required.", flush=True)
        return
    baseline_year = HISTORIC_YEAR
    rows = []
    co2 = {}
    generation = {}
    operating_groups = {}
    for year in solved:
        network = pypsa.Network(_horizon_path(year))
        operating_groups[year] = opex_by_group(network)
        rows.append(
            {
                "year": year,
                "emissions": annual_co2_tonnes(network),
                "cost": resource_cost(network),
                "investment": float(network.statistics.capex().sum()),
                "operating": float(network.statistics.opex().sum()),
            }
        )
        co2[year] = _priced_link_co2(network)
        generation[year] = _priced_power_generation(network)
        label = "HISTORIC" if year == baseline_year else "PRICE"
        print(f"Read {year}-{label} for the horizon chart", flush=True)
    base = next(row for row in rows if row["year"] == baseline_year)
    points = []
    for row in rows:
        delta_e = float(base["emissions"]) - float(row["emissions"])
        if row["year"] == baseline_year or delta_e == 0.0:
            mac = 0.0
        else:
            mac = (float(row["cost"]) - float(base["cost"])) / delta_e
        points.append(
            {
                "year": row["year"],
                "mac": mac,
                "emissions_mt": float(row["emissions"]) / 1e6,
                "investment_bn": (float(row["investment"]) - float(base["investment"])) / 1e9,
                "operating_bn": (float(row["operating"]) - float(base["operating"])) / 1e9,
            }
        )
    for row in points:
        price = _carbon_price(int(row["year"]))
        row["co2_price"] = 0.0 if price is None else price
    ordered = pd.DataFrame(points)
    ordered.to_csv(RESULTS_DIR / "priced_horizon_macc.csv", index=False)
    base_groups = operating_groups[baseline_year]
    operating_rows = []
    for year in solved:
        for name in OPEX_ORDER:
            operating_rows.append(
                {
                    "year": year,
                    "technology": name,
                    "change_bn": (operating_groups[year][name] - base_groups[name]) / 1e9,
                }
            )
    operating_bands = pd.DataFrame(operating_rows)
    operating_bands.to_csv(RESULTS_DIR / "priced_horizon_operating.csv", index=False)
    wedges = _horizon_wedges(co2, generation, solved, baseline_year)
    later = ordered.loc[ordered["year"] != baseline_year].reset_index(drop=True)
    baseline_mt = float(ordered.loc[ordered["year"] == baseline_year, "emissions_mt"].iloc[0])
    _draw_priced_horizon(
        later,
        wedges,
        later["mac"].tolist(),
        later["investment_bn"].tolist(),
        f"Marginal abatement cost vs {baseline_year} priced system (EUR/t CO2)",
        f"Priced systems: emissions and added investment vs the {baseline_year} priced system",
        f"Added investment vs {baseline_year}",
        f"Added annual investment vs {baseline_year} (billion EUR/year)",
        "#9b2226",
        "figure7_priced_horizons.png",
        WEDGE_COLORS,
        WEDGE_ORDER,
        baseline_mt=baseline_mt,
    )
    _draw_priced_horizon(
        ordered,
        wedges,
        ordered["co2_price"].tolist(),
        ordered["investment_bn"].tolist(),
        "CO2 shadow price (EUR/t)",
        "Priced systems: emissions and added investment against the CO2 shadow price",
        f"Added investment vs {baseline_year}",
        f"Added annual investment vs {baseline_year} (billion EUR/year)",
        "#9b2226",
        "figure7_priced_shadow.png",
        WEDGE_COLORS,
        WEDGE_ORDER,
    )
    _draw_priced_horizon(
        later,
        wedges,
        later["mac"].tolist(),
        later["operating_bn"].tolist(),
        f"Marginal abatement cost vs {baseline_year} priced system (EUR/t CO2)",
        f"Priced systems: emissions and the operating-cost decrease vs {baseline_year}",
        f"Operating cost change vs {baseline_year}",
        f"Operating cost change vs {baseline_year} (billion EUR/year)",
        "#1d4e89",
        "figure8_priced_horizons.png",
        OPEX_COLORS,
        OPEX_ORDER,
        baseline_mt=baseline_mt,
        cost_bands=operating_bands,
    )
    _draw_priced_horizon(
        ordered,
        wedges,
        ordered["co2_price"].tolist(),
        ordered["operating_bn"].tolist(),
        "CO2 shadow price (EUR/t)",
        "Priced systems: emissions and the operating-cost decrease against the CO2 shadow price",
        f"Operating cost change vs {baseline_year}",
        f"Operating cost change vs {baseline_year} (billion EUR/year)",
        "#1d4e89",
        "figure8_priced_shadow.png",
        OPEX_COLORS,
        OPEX_ORDER,
        cost_bands=operating_bands,
    )
    print(f"Wrote priced-horizon charts in {FIGURE_DIR}.", flush=True)


def _draw_priced_horizon(
    ordered: pd.DataFrame,
    wedges: pd.DataFrame,
    horizontal: list[float],
    values: list[float],
    xlabel: str,
    title: str,
    value_label: str,
    value_ylabel: str,
    value_color: str,
    filename: str,
    colors: dict[str, str],
    order: tuple[str, ...],
    baseline_mt: float | None = None,
    cost_bands: pd.DataFrame | None = None,
) -> None:
    """Emissions and one cost series along one horizontal axis.

    Investment charts fill the emission reduction from the first priced year. Operating-cost
    charts instead stack the fuel and variable-cost change on the right axis.
    """
    emissions = ordered["emissions_mt"].tolist()
    ceiling = emissions[0] if baseline_mt is None else baseline_mt
    labels = [str(int(year)) for year in ordered["year"]]
    present = [
        technology
        for technology in order
        if float(wedges.loc[wedges["technology"] == technology, "abatement_mt"].max()) > 1
    ]
    bands = {}
    for technology in present:
        band = []
        for year in ordered["year"]:
            chosen = wedges.loc[
                (wedges["year"] == year) & (wedges["technology"] == technology),
                "abatement_mt",
            ]
            band.append(float(chosen.iloc[0]) if len(chosen) else 0.0)
        bands[technology] = band
    stretches = []
    start = 0
    for index in range(1, len(horizontal)):
        if horizontal[index] + 1e-6 < horizontal[index - 1]:
            stretches.append((start, index))
            start = index
    stretches.append((start, len(horizontal)))
    figure, axis = plt.subplots(figsize=(11, 6.6))
    labelled = set()
    if cost_bands is None:
        for start, stop in stretches:
            if stop - start < 2:
                continue
            top = [ceiling] * (stop - start)
            xs = horizontal[start:stop]
            for technology in present:
                band = bands[technology][start:stop]
                bottom = [top[index] - band[index] for index in range(len(xs))]
                axis.fill_between(
                    xs,
                    bottom,
                    top,
                    color=colors[technology],
                    label=technology if technology not in labelled else None,
                    linewidth=0.4,
                    edgecolor="white",
                )
                labelled.add(technology)
                top = bottom
    axis.plot(horizontal, emissions, color="black", linewidth=1.1, marker="o", markersize=4.5, zorder=4)
    for index, label in enumerate(labels):
        at_end = index == len(labels) - 1
        axis.annotate(
            label,
            (horizontal[index], emissions[index]),
            textcoords="offset points",
            xytext=(-8, 8) if at_end else (4, 6),
            ha="right" if at_end else "left",
            fontsize=8,
        )
    axis.set_xlabel(xlabel)
    axis.set_ylabel("Total CO2 emissions (Mt/year)")
    axis.set_xlim(left=min(0.0, min(horizontal)))
    axis.grid(True, linewidth=0.3)
    cost_axis = axis.twinx()
    if cost_bands is not None:
        chosen = [
            technology
            for technology in order
            if float(cost_bands.loc[cost_bands["technology"] == technology, "change_bn"].abs().max()) > 0.5
        ]
        series = {}
        for technology in chosen:
            band = []
            for year in ordered["year"]:
                match = cost_bands.loc[
                    (cost_bands["year"] == year) & (cost_bands["technology"] == technology),
                    "change_bn",
                ]
                band.append(float(match.iloc[0]) if len(match) else 0.0)
            series[technology] = band
        for start, stop in stretches:
            if stop - start < 2:
                continue
            xs = horizontal[start:stop]
            negative = [0.0] * (stop - start)
            positive = [0.0] * (stop - start)
            for technology in chosen:
                change = series[technology][start:stop]
                below = [min(value, 0.0) for value in change]
                above = [max(value, 0.0) for value in change]
                if any(below):
                    floor = [negative[index] + below[index] for index in range(len(xs))]
                    cost_axis.fill_between(
                        xs,
                        floor,
                        negative,
                        color=colors[technology],
                        label=technology if technology not in labelled else None,
                        linewidth=0.4,
                        edgecolor="white",
                        zorder=2,
                    )
                    labelled.add(technology)
                    negative = floor
                if any(above):
                    raised = [positive[index] + above[index] for index in range(len(xs))]
                    cost_axis.fill_between(
                        xs,
                        positive,
                        raised,
                        color=colors[technology],
                        label=technology if technology not in labelled else None,
                        linewidth=0.4,
                        edgecolor="white",
                        zorder=2,
                    )
                    labelled.add(technology)
                    positive = raised
    cost_axis.plot(
        horizontal,
        values,
        color=value_color,
        linewidth=2,
        marker="s",
        markersize=5,
        label=value_label,
        zorder=5,
    )
    cost_axis.set_ylabel(value_ylabel, color=value_color)
    cost_axis.tick_params(axis="y", colors=value_color)
    cost_axis.axhline(0.0, color=value_color, linewidth=0.4, linestyle=":")
    handles, legend_labels = axis.get_legend_handles_labels()
    extra_handles, extra_labels = cost_axis.get_legend_handles_labels()
    axis.legend(
        handles + extra_handles,
        legend_labels + extra_labels,
        loc="center left",
        bbox_to_anchor=(1.14, 0.5),
        frameon=False,
        fontsize=8,
    )
    figure.suptitle(title, fontsize=13)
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
    figure_priced_macc()


if __name__ == "__main__":
    main()
