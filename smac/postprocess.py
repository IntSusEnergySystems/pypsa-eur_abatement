# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Read solved coalitions and write the Shapley abatement costs.

A Shapley year is written only when every coalition on the fifteen removal orders
exists. The reference-versus-priced comparison is written whenever those two
networks exist.
"""

from __future__ import annotations

import pandas as pd

from smac.common import RESULTS_DIR, YEARS, coalition_path, locate_network, priced_name, reference_name
from smac.metrics import contributions
from smac.permutations import coalitions, removal_orders


def required_coalitions(year: int) -> list[frozenset[str]]:
    found: list[frozenset[str]] = []
    seen: set[frozenset[str]] = set()
    for order in removal_orders():
        for removed in coalitions(order):
            if removed in seen:
                continue
            seen.add(removed)
            found.append(removed)
    return found


def missing_coalitions(year: int) -> list[frozenset[str]]:
    return [removed for removed in required_coalitions(year) if not coalition_path(year, removed).exists()]


def collect_year(year: int) -> pd.DataFrame:
    """Shapley table for one year. Raises if a coalition has not been solved."""
    import pypsa

    from smac.accounts import annual_co2_tonnes, resource_cost

    missing = missing_coalitions(year)
    if missing:
        names = ", ".join("+".join(sorted(item)) or "priced" for item in missing[:8])
        raise SystemExit(f"{year} is missing {len(missing)} coalitions, including {names}.")
    costs = {}
    emissions = {}
    for removed in required_coalitions(year):
        network = pypsa.Network(coalition_path(year, removed))
        costs[removed] = resource_cost(network)
        emissions[removed] = annual_co2_tonnes(network)
        label = "+".join(sorted(removed)) or "priced"
        print(f"Read {year} {label}", flush=True)
    frame = contributions(costs, emissions)
    frame.insert(0, "year", year)
    marginals = frame.attrs["marginals"].copy()
    marginals.insert(0, "year", year)
    frame.attrs["marginals"] = marginals
    return frame


def write_year(year: int) -> bool:
    """Write one year when it is complete. Return False when coalitions are missing."""
    from smac.figures import figure_year

    missing = missing_coalitions(year)
    if missing:
        print(
            f"Leave {year} Shapley costs out: {len(missing)} coalitions are not solved.",
            flush=True,
        )
        return False
    frame = collect_year(year)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    table = RESULTS_DIR / f"shapley_{year}.csv"
    frame.to_csv(table, index=False)
    marginals = RESULTS_DIR / f"marginals_{year}.csv"
    frame.attrs["marginals"].to_csv(marginals, index=False)
    figure_year(frame, year)
    print(f"Wrote {table}.", flush=True)
    return True


def write_system_comparison(years: list[int] | None = None) -> None:
    """Compare the reference and the priced system for each solved year."""
    from smac.figures import figure_reference_priced
    from smac.system import comparison_table

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    for year in years or list(YEARS):
        missing = [
            name
            for name in (reference_name(year), priced_name(year))
            if not locate_network(name).exists()
        ]
        if missing:
            print(f"Leave the {year} system comparison out: {', '.join(missing)} is not solved.", flush=True)
            continue
        frame = comparison_table(year)
        path = RESULTS_DIR / f"reference_priced_{year}.csv"
        frame.to_csv(path, index=False)
        figure_reference_priced(frame, year)
        print(f"Wrote {path.name}.", flush=True)


def write_available(years: list[int] | None = None) -> None:
    """Write the method charts, the system comparison, every complete year, and the combined table."""
    from smac.figures import figure_method, figure_removal_orders

    figure_method()
    figure_removal_orders()
    write_system_comparison(years)
    written = []
    for year in years or list(YEARS):
        if write_year(year):
            written.append(year)
    if not written:
        return
    frames = [pd.read_csv(RESULTS_DIR / f"shapley_{year}.csv") for year in YEARS if (RESULTS_DIR / f"shapley_{year}.csv").exists()]
    if frames:
        combined = pd.concat(frames, ignore_index=True)
        path = RESULTS_DIR / "shapley_all.csv"
        combined.to_csv(path, index=False)
        from smac.figures import figure_horizons

        figure_horizons(combined)
        print(f"Wrote {path}.", flush=True)


def main() -> None:
    write_available()


if __name__ == "__main__":
    main()
