# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Draw Shapley, TMAC and TSMAC abatement costs for each solved year.

Reads the tables already written by the three post-processors. It does not
solve a network.

    pixi run study-compare
    pixi run python -m study.postprocess --year 2030
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from smac.common import RESULTS_DIR as SMAC_RESULTS
from tmac.common import RESULTS_DIR as TMAC_RESULTS
from tmac.common import YEARS
from tsmac.common import RESULTS_DIR as TSMAC_RESULTS
from tsmac.common import TECHNOLOGIES

ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = ROOT / "study" / "results"
FIGURE_DIR = RESULTS_DIR / "figures"

_METHODS = (
    ("shapley", "Shapley", "#3b6ea5"),
    ("tmac", "TMAC", "#222222"),
    ("tsmac", "TSMAC", "#e07a3d"),
)
_LABELS = {item["technology"]: item["label"] for item in TECHNOLOGIES}
_BENCHMARKS = {item["technology"]: item["fossil"] for item in TECHNOLOGIES}


def _finite(value) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return math.nan
    if not math.isfinite(number):
        return math.nan
    return number


def _read(path: Path, column: str, year: int, method: str) -> list[dict]:
    if not path.exists():
        print(f"Leave {method} out of {year}: {path} is missing.", flush=True)
        return []
    frame = pd.read_csv(path)
    rows = []
    for record in frame.itertuples(index=False):
        technology = str(record.technology)
        if technology not in _LABELS:
            continue
        rows.append(
            {
                "year": year,
                "technology": technology,
                "label": _LABELS[technology],
                "method": method,
                "eur_per_t": _finite(getattr(record, column)),
                "benchmark": _BENCHMARKS[technology] if method == "tsmac" else "",
                "note": str(getattr(record, "note", "") or ""),
            }
        )
    return rows


def collect(years: list[int]) -> pd.DataFrame:
    """One row per technology, year and method."""
    rows = []
    for year in years:
        rows.extend(_read(SMAC_RESULTS / f"shapley_{year}.csv", "abatement_eur_per_t", year, "shapley"))
        rows.extend(_read(TMAC_RESULTS / f"technology_mac_{year}.csv", "mac_eur_per_t", year, "tmac"))
        rows.extend(
            _read(TSMAC_RESULTS / f"technology_abatement_{year}.csv", "abatement_eur_per_t", year, "tsmac")
        )
    return pd.DataFrame(rows)


def _caption() -> str:
    benchmarks = "; ".join(f"{item['label']}: {item['fossil']}" for item in TECHNOLOGIES)
    return (
        "TMAC:  MAC = (C_priced − C_without) / (E_without − E_priced)\n"
        "Shapley:  AC = −φ^C / φ^E.  φ^C and φ^E are the means, over 10 removal orders, of\n"
        "    C(after removing i) − C(before) and E(after removing i) − E(before).\n"
        "TSMAC:  AC = (C_technology − C_benchmark) / (E_benchmark − E_technology).\n"
        "    Output below 1 TWh, or 1 Mt for the CO2 network, is shown as 0.\n"
        "C is annual investment plus operation. The carbon payment is not in C. E is annual atmosphere CO2.\n"
        f"TSMAC benchmarks — {benchmarks}."
    )


def _figure(frame: pd.DataFrame, year: int, path: Path) -> None:
    technologies = [item["technology"] for item in TECHNOLOGIES]
    labels = [_LABELS[key] for key in technologies]
    figure, axis = plt.subplots(figsize=(11.2, 9.2))
    height = 0.8 / len(_METHODS)
    for offset, (method, name, color) in enumerate(_METHODS):
        chosen = frame.loc[frame["method"] == method].drop_duplicates("technology").set_index("technology")
        values = [
            float(chosen.at[key, "eur_per_t"]) if key in chosen.index else math.nan
            for key in technologies
        ]
        positions = [index + (offset - (len(_METHODS) - 1) / 2) * height for index in range(len(technologies))]
        axis.barh(positions, values, height=height * 0.9, color=color, label=name)
    axis.set_yticks(range(len(labels)))
    axis.set_yticklabels(labels)
    axis.invert_yaxis()
    axis.axvline(0.0, color="black", linewidth=0.6)
    axis.set_xlabel("Abatement cost (EUR/t)")
    axis.set_title(f"{year} abatement cost: Shapley, TMAC and TSMAC")
    axis.grid(True, axis="x", linewidth=0.3)
    axis.legend(frameon=False, fontsize=8, loc="lower left", bbox_to_anchor=(1.01, 0.0))
    figure.text(0.01, 0.01, _caption(), fontsize=7.5, ha="left", va="bottom")
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.tight_layout(rect=(0, 0.22, 1, 1))
    figure.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(figure)


def _definitions(frame: pd.DataFrame) -> str:
    lines = [
        "# Abatement cost definitions",
        "",
        "All three numbers are EUR per tonne of CO2. They use the same sign:",
        "a negative cost means the technology avoids a tonne at a resource cost",
        "below the alternative it is compared with.",
        "",
        "C is annualised investment plus operating cost. The carbon payment is",
        "in the solver objective and is not part of C. E is the final",
        "`co2 atmosphere` store divided by the number of represented years.",
        "",
        "## TMAC",
        "",
        "One technology is removed from the priced system of the same year.",
        "Every other technology can still be built. The existing fleet stays.",
        "",
        "```",
        "ΔE = E(without i) − E(priced)",
        "ΔC = C(priced) − C(without i)",
        "MAC = ΔC / ΔE",
        "```",
        "",
        "The column is `mac_eur_per_t` in `tmac/results/technology_mac_{year}.csv`.",
        "The ratio is left empty when removing the technology does not change emissions.",
        "",
        "## Shapley",
        "",
        "Ten removal orders, seed 20260301, are shared by 2030, 2040 and 2050.",
        "At the step that removes technology i, S is the set still available",
        "just before that step.",
        "",
        "```",
        "ΔC = C(S without i) − C(S)",
        "ΔE = E(S without i) − E(S)",
        "φ^C = mean of ΔC over the ten orders",
        "φ^E = mean of ΔE over the ten orders",
        "AC = −φ^C / φ^E",
        "```",
        "",
        "A positive φ^C means the technology lowers resource cost. A positive",
        "φ^E means it lowers emissions. The minus sign puts the ratio on the",
        "same side of zero as the TMAC cost. The column is `abatement_eur_per_t`",
        "in `smac/results/shapley_{year}.csv`.",
        "",
        "## TSMAC",
        "",
        "This is the engineering cost of the service delivered in the priced",
        "run, against one benchmark that supplies the same annual quantity and",
        "runs flat through the year. The carbon price is not added to either cost.",
        "",
        "```",
        "AC = (C_technology − C_benchmark) / (E_benchmark − E_technology)",
        "```",
        "",
        "If the service is below 1,000,000 MWh, the plotted cost is 0. The CO2",
        "network uses the same numeric cutoff in tonnes, so a flow below 1 Mt",
        "is also shown as 0. The column is `abatement_eur_per_t` in",
        "`tsmac/results/technology_abatement_{year}.csv`.",
        "",
        "Benchmarks:",
        "",
    ]
    for item in TECHNOLOGIES:
        lines.append(f"- {item['label']}: {item['fossil']}")
    lines.extend(
        [
            "",
            "Solar, onshore wind, offshore wind, nuclear and transmission are",
            "priced against a new CCGT. Transmission counts the electricity moved",
            "on AC lines and DC links, and a border crossing is counted on each",
            "border. Batteries are priced against a new OCGT. Charging electricity",
            "is valued at the bus marginal price, and its emissions use the priced",
            "system's fossil electricity intensity. Electric-vehicle batteries are",
            "left out. Electrolysis is priced against a new SMR. Its electricity is",
            "valued at the bus marginal price. The hydrogen network is priced",
            "against a new SMR that produces the hydrogen the pipelines move.",
            "The electrolyser is left out of that cost, and hydrogen that crosses",
            "several pipelines is counted on each one. Renovation and heat pumps",
            "are priced against a new gas boiler of the same heat system. A central",
            "boiler uses an overbuild of 1.0. Any other boiler uses the decentral",
            "cost and an overbuild of 1.1. Heat-pump electricity is valued at the",
            "bus marginal price. The CO2 network is priced against venting: the",
            "alternative emits the tonnes the pipelines move and has no resource",
            "cost. The network cost is the pipeline capital. Capture plants are",
            "left out.",
            "",
            "## Notes stored with the TSMAC rows",
            "",
        ]
    )
    notes = frame.loc[frame["method"] == "tsmac"]
    if notes.empty:
        lines.append("No TSMAC table was available.")
    else:
        for row in notes.sort_values(["year", "technology"]).itertuples(index=False):
            text = row.note.strip() or "No extra note."
            lines.append(f"- {int(row.year)} {row.label}: {text}")
    lines.append("")
    return "\n".join(lines)


def write(years: list[int] | None = None) -> None:
    """Write one comparison chart per year, the combined table, and the definitions."""
    selected = list(years or YEARS)
    frame = collect(selected)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / "definitions.md").write_text(_definitions(frame), encoding="utf-8")
    if frame.empty:
        print("No Shapley, TMAC or TSMAC tables were found.", flush=True)
        return
    frame.to_csv(RESULTS_DIR / "comparison_all.csv", index=False)
    for year in selected:
        chosen = frame.loc[frame["year"] == year]
        if chosen.empty:
            print(f"Leave {year} comparison out: no cost table was found.", flush=True)
            continue
        chosen.to_csv(RESULTS_DIR / f"comparison_{year}.csv", index=False)
        _figure(chosen, year, FIGURE_DIR / f"comparison_{year}.png")
        print(f"Wrote the {year} comparison of Shapley, TMAC and TSMAC.", flush=True)
    print(f"Definitions: {RESULTS_DIR / 'definitions.md'}", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--year", type=int, action="append")
    args = parser.parse_args()
    write(args.year or list(YEARS))


if __name__ == "__main__":
    main()
