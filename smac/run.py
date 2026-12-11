# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Solve the Shapley study, then write its costs.

Each year solves the reference, reads its CO2 shadow price, then solves the
priced system, the fifteen single exclusions and the combined removals. A
network that already exists, including one solved earlier under ``results/tmac``,
is kept. This does not start unless invoked.

    pixi run smac
    pixi run smac-year year=2030
    pixi run smac-report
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

from smac.common import (  # noqa: E402
    ROOT,
    YEARS,
    base_scenario_names,
    config_path,
    dump_yaml,
    load_yaml,
    locate_network,
    reference_name,
    scenario_name,
    scenario_path,
)
from smac.generate import main as write_configs  # noqa: E402
from smac.generate import with_shadow_price  # noqa: E402
from smac.permutations import combined_removals  # noqa: E402


def _run(cmd: list[str]) -> None:
    print("\n$ " + " ".join(cmd), flush=True)
    subprocess.run(cmd, cwd=ROOT, check=True)


def _selector(directory: Path, year: int, scenario: str) -> Path:
    """Point snakemake at one scenario. The selector repeats the whole run block."""
    run = dict(load_yaml(config_path(year))["run"])
    run["name"] = [scenario]
    path = directory / f"{scenario}.yaml"
    dump_yaml(path, {"run": run})
    return path


def solve_scenario(year: int, scenario: str, cores: str, directory: Path) -> None:
    print(f"\n=== {scenario}: solve ===", flush=True)
    cmd = [
        "pixi",
        "run",
        "--",
        "snakemake",
        "--cores",
        cores,
        "--rerun-incomplete",
        "--configfile",
        str(config_path(year)),
        str(_selector(directory, year, scenario)),
    ]
    _run(cmd)


def publish_shadow_price(year: int, price: float) -> None:
    path = scenario_path(year)
    dump_yaml(path, with_shadow_price(load_yaml(path), price))
    print(f"{year}: CO2 price {price:.6g} EUR/t written into {path.name}.", flush=True)


def solve_year(year: int, cores: str, directory: Path) -> None:
    from smac.price import read_shadow_price

    if not config_path(year).exists():
        raise SystemExit(f"Missing {config_path(year)}. Run python -m smac.generate.")
    reference = reference_name(year)
    if locate_network(reference).exists():
        print(f"Keep {reference}: already solved.", flush=True)
    else:
        solve_scenario(year, reference, cores, directory)
    price = read_shadow_price(locate_network(reference))
    publish_shadow_price(year, price)
    for scenario in base_scenario_names(year):
        if scenario == reference:
            continue
        if locate_network(scenario).exists():
            print(f"Keep {scenario}: already solved.", flush=True)
            continue
        solve_scenario(year, scenario, cores, directory)
    for removed in combined_removals():
        scenario = scenario_name(year, removed)
        if locate_network(scenario).exists():
            print(f"Keep {scenario}: already solved.", flush=True)
            continue
        solve_scenario(year, scenario, cores, directory)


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
    parser.add_argument("--year", type=_year_argument, action="append")
    parser.add_argument(
        "--cores",
        default=os.environ.get("SMAC_CORES", "all"),
        help="Cores passed to snakemake. Default: all, or the SMAC_CORES variable.",
    )
    parser.add_argument(
        "--report",
        action="store_true",
        help="Write the Shapley tables from networks that are already solved.",
    )
    args = parser.parse_args()
    years = args.year or list(YEARS)
    write_configs()
    if not args.report:
        with tempfile.TemporaryDirectory(prefix="smac-run-") as tmp:
            directory = Path(tmp)
            for year in years:
                solve_year(year, args.cores, directory)
    from smac.postprocess import write_available

    write_available(years)
    print("\nSMAC report finished.", flush=True)


if __name__ == "__main__":
    main()
