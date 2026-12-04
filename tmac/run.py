# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Solve the technology abatement runs, one scenario at a time.

For each planning year the order is:

1. Solve ``{year}-REF`` with the default PyPSA CO2 budget.
2. Read the shadow price of ``CO2Limit-upper``.
3. Write that price into the priced reference and the eleven exclusions.
4. Solve those twelve runs. Each exclusion removes one technology.
5. When the priced run finishes, write the technology-specific costs in ``tsmac``.
   The 2050 priced run also writes the four priced-horizon charts.
6. Write the marginal abatement cost table and the two figures.

This does not start unless invoked.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tmac.common import (  # noqa: E402
    RESULTS_DIR,
    ROOT,
    YEARS,
    config_path,
    dump_yaml,
    load_yaml,
    priced_name,
    reference_name,
    scenario_names,
    scenario_path,
    solved_network_path,
)
from tmac.generate import with_shadow_price  # noqa: E402


def _run(cmd: list[str]) -> None:
    print("\n$ " + " ".join(cmd), flush=True)
    subprocess.run(cmd, cwd=ROOT, check=True)


def _selector(directory: Path, year: int, scenario: str) -> Path:
    """Point snakemake at one scenario.

    Snakemake replaces a config section instead of merging inside it, so the
    selector repeats the whole ``run`` block and changes only the name.
    """
    run = dict(load_yaml(config_path(year))["run"])
    run["name"] = [scenario]
    path = directory / f"{scenario}.yaml"
    dump_yaml(path, {"run": run})
    return path


def _snakemake(cores: str, config_files: list[Path]) -> None:
    cmd = [
        "pixi",
        "run",
        "--",
        "snakemake",
        "--cores",
        cores,
        "--rerun-incomplete",
        "--configfile",
    ]
    cmd.extend(str(path) for path in config_files)
    _run(cmd)


def solve_scenario(year: int, scenario: str, cores: str, directory: Path) -> None:
    print(f"\n=== {scenario}: solve ===", flush=True)
    _snakemake(cores, [config_path(year), _selector(directory, year, scenario)])


def publish_shadow_price(year: int, price: float) -> None:
    path = scenario_path(year)
    dump_yaml(path, with_shadow_price(load_yaml(path), price))
    print(f"{year}: CO2 price {price:.6g} EUR/t written into {path.name}.", flush=True)


def collect_year(year: int):
    """Read the solved priced reference and whichever exclusions exist."""
    import pypsa

    from tmac.common import EXCLUSIONS
    from tmac.metrics import annual_co2_tonnes, mac_table, resource_cost

    priced = solved_network_path(priced_name(year))
    if not priced.exists():
        raise SystemExit(f"Missing priced reference {priced}.")
    network = pypsa.Network(priced)
    reference = {"cost": resource_cost(network), "emissions": annual_co2_tonnes(network)}
    rows = []
    for key, label, _title in EXCLUSIONS:
        path = solved_network_path(f"{year}-{label}")
        if not path.exists():
            print(f"Leave {year}-{label} out: not solved yet.", flush=True)
            continue
        removed = pypsa.Network(path)
        rows.append(
            {
                "technology": key,
                "cost": resource_cost(removed),
                "emissions": annual_co2_tonnes(removed),
            }
        )
    return mac_table(reference, rows)


def write_year_outputs(year: int) -> None:
    from tmac.figures import write_figures

    frame = collect_year(year)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    table = RESULTS_DIR / f"technology_mac_{year}.csv"
    frame.to_csv(table, index=False)
    write_figures(frame, year, RESULTS_DIR / "figures")
    from tmac.study_figures import write_year as write_study_figures

    write_study_figures(year)
    print(f"Wrote {table}.", flush=True)


def solve_year(year: int, cores: str, directory: Path) -> None:
    if not config_path(year).exists():
        raise SystemExit(f"Missing {config_path(year)}. Run python -m tmac.generate.")
    solve_scenario(year, reference_name(year), cores, directory)
    from tmac.price import read_shadow_price

    price = read_shadow_price(solved_network_path(reference_name(year)))
    publish_shadow_price(year, price)
    for scenario in scenario_names(year):
        if scenario == reference_name(year):
            continue
        solve_scenario(year, scenario, cores, directory)
        if scenario == priced_name(year):
            from tsmac.run import write_year as write_technology_specific

            write_technology_specific(year)
            if year == 2050:
                from tmac.study_figures import figure_priced_macc

                figure_priced_macc()
        else:
            write_year_outputs(year)
            from tsmac.run import write_battery

            write_battery(year)


def _year_argument(value: str) -> int:
    text = value.split("=", 1)[-1]
    try:
        year = int(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"expected a planning year, got {value!r}") from exc
    if year not in YEARS:
        raise argparse.ArgumentTypeError(
            f"{year} is not one of {', '.join(str(item) for item in YEARS)}"
        )
    return year


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--year",
        type=_year_argument,
        action="append",
        help="Planning year. Repeat to select several. Default: 2030, 2040 and 2050.",
    )
    parser.add_argument(
        "--cores",
        default=os.environ.get("TMAC_CORES", "all"),
        help="Cores passed to snakemake. Default: all, or the TMAC_CORES variable.",
    )
    args = parser.parse_args()
    years = args.year or list(YEARS)
    with tempfile.TemporaryDirectory(prefix="tmac-run-") as tmp:
        directory = Path(tmp)
        for year in years:
            solve_year(year, args.cores, directory)
    print("\nTMAC scenarios finished.", flush=True)


if __name__ == "__main__":
    main()
