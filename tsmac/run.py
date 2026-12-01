# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Write the technology-specific abatement costs from solved TMAC priced runs.

No new optimisation is started. Each planning year is read from
``results/tmac/{year}-PRICE``.
"""

from __future__ import annotations

import argparse

import pandas as pd
import pypsa

from tsmac.common import RESULTS_DIR, YEARS, cost_path, priced_network_path, tmac_table_path
from tsmac.extract import technology_table
from tsmac.figures import figure_horizons, figure_year


def battery_row(year: int) -> pd.DataFrame | None:
    """The TMAC system comparison for batteries, kept out of the engineering table."""
    path = tmac_table_path(year)
    if not path.exists():
        print(f"Leave the {year} battery row out: {path.name} is not written yet.", flush=True)
        return None
    table = pd.read_csv(path)
    chosen = table.loc[table["technology"] == "batteries"]
    if chosen.empty:
        raise SystemExit(f"{path} has no batteries row.")
    row = chosen.iloc[0]
    return pd.DataFrame(
        [
            {
                "year": year,
                "technology": "batteries",
                "label": "Batteries",
                "method": "tmac_system",
                "delta_cost": float(row["delta_cost"]),
                "delta_emissions_t": float(row["delta_emissions_t"]),
                "abatement_eur_per_t": float(row["mac_eur_per_t"]),
                "note": (
                    "A battery shifts electricity, so it is not priced as a new gas plant. "
                    "This is the TMAC whole-system cost of blocking new batteries: "
                    "(priced resource cost - exclusion resource cost) / "
                    "(exclusion emissions - priced emissions)."
                ),
            }
        ]
    )


def write_year(year: int) -> pd.DataFrame:
    network_path = priced_network_path(year)
    costs_file = cost_path(year)
    if not network_path.exists():
        raise SystemExit(f"Missing priced network {network_path}.")
    if not costs_file.exists():
        raise SystemExit(f"Missing cost file {costs_file}.")
    costs = pd.read_csv(costs_file, index_col=0)
    network = pypsa.Network(network_path)
    frame = technology_table(network, costs)
    frame.insert(0, "year", year)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    frame.to_csv(RESULTS_DIR / f"technology_abatement_{year}.csv", index=False)
    write_battery(year)
    figure_year(frame, year, RESULTS_DIR / "figures" / f"figure_abatement_{year}.png")
    _refresh_combined()
    print(f"Wrote technology-specific abatement costs for {year}.", flush=True)
    print(
        frame[["label", "output_mwh", "technology_cost", "fossil_cost", "abatement_eur_per_t"]].to_string(
            index=False
        ),
        flush=True,
    )
    return frame


def write_battery(year: int) -> None:
    """Write the battery row once the TMAC exclusion table exists."""
    row = battery_row(year)
    if row is None:
        return
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    row.to_csv(RESULTS_DIR / f"battery_system_{year}.csv", index=False)
    _refresh_combined()


def _refresh_combined() -> None:
    frames = []
    batteries = []
    for year in YEARS:
        table = RESULTS_DIR / f"technology_abatement_{year}.csv"
        if table.exists():
            frames.append(pd.read_csv(table))
        battery = RESULTS_DIR / f"battery_system_{year}.csv"
        if battery.exists():
            batteries.append(pd.read_csv(battery))
    if frames:
        combined = pd.concat(frames, ignore_index=True)
        combined.to_csv(RESULTS_DIR / "technology_abatement_all.csv", index=False)
        figure_horizons(combined, RESULTS_DIR / "figures" / "figure_abatement_horizons.png")
    if batteries:
        pd.concat(batteries, ignore_index=True).to_csv(RESULTS_DIR / "battery_system_all.csv", index=False)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--year", type=int, action="append")
    args = parser.parse_args()
    years = args.year or list(YEARS)
    for year in years:
        write_year(year)


if __name__ == "__main__":
    main()
