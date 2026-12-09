# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Solve the carbon-price ladder, or write the curve from solved networks.

This does not start unless invoked, and it does not solve SMAC scenarios.

    pixi run cpac
    pixi run cpac-year year=2030
    pixi run cpac-report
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

from cpac.common import PRICES, config_path, dump_yaml, load_yaml, scenario_name, solved_network_path  # noqa: E402
from cpac.generate import main as write_configs  # noqa: E402
from smac.common import ROOT, YEARS  # noqa: E402


def _run(cmd: list[str]) -> None:
    print("\n$ " + " ".join(cmd), flush=True)
    subprocess.run(cmd, cwd=ROOT, check=True)


def _selector(directory: Path, year: int, scenario: str) -> Path:
    run = dict(load_yaml(config_path(year))["run"])
    run["name"] = [scenario]
    path = directory / f"{scenario}.yaml"
    dump_yaml(path, {"run": run})
    return path


def solve_year(year: int, cores: str, directory: Path) -> None:
    if not config_path(year).exists():
        raise SystemExit(f"Missing {config_path(year)}. Run python -m cpac.generate.")
    for price in PRICES:
        scenario = scenario_name(year, price)
        if solved_network_path(year, price).exists():
            print(f"Keep {scenario}: already solved.", flush=True)
            continue
        print(f"\n=== {scenario}: solve ===", flush=True)
        _run(
            [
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
        )


def _year_argument(value: str) -> int:
    text = value.split("=", 1)[-1]
    try:
        year = int(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"expected a planning year, got {value!r}") from exc
    if year not in YEARS:
        raise argparse.ArgumentTypeError(f"{year} is not one of {', '.join(str(item) for item in YEARS)}")
    return year


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--year", type=_year_argument, action="append")
    parser.add_argument("--cores", default=os.environ.get("CPAC_CORES", "all"))
    parser.add_argument("--report", action="store_true", help="Draw the curve from networks already solved.")
    args = parser.parse_args()
    years = args.year or list(YEARS)
    write_configs()
    if not args.report:
        with tempfile.TemporaryDirectory(prefix="cpac-run-") as tmp:
            directory = Path(tmp)
            for year in years:
                solve_year(year, args.cores, directory)
    from cpac.postprocess import write

    write(years)


if __name__ == "__main__":
    main()
