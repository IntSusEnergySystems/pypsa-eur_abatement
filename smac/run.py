# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Solve the combined SMAC removals, then write the Shapley costs.

The priced system and the eleven single-technology exclusions are read from
TMAC. This command solves only coalitions that freeze two or more technologies,
including the one coalition that freezes all eleven. It does not solve TMAC,
and it does not start unless invoked. `pixi run study` solves both.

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
    config_path,
    dump_yaml,
    load_yaml,
    scenario_name,
)
from smac.generate import main as write_configs  # noqa: E402
from smac.permutations import combined_removals  # noqa: E402


def _run(cmd: list[str]) -> None:
    print("\n$ " + " ".join(cmd), flush=True)
    subprocess.run(cmd, cwd=ROOT, check=True)


def _selector(directory: Path, year: int, scenario: str) -> Path:
    """Point snakemake at one SMAC scenario without changing the TMAC config."""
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


def solve_year(year: int, cores: str, directory: Path) -> None:
    from smac.common import solved_network_path

    if not config_path(year).exists():
        raise SystemExit(f"Missing {config_path(year)}. Run python -m smac.generate.")
    for removed in combined_removals():
        scenario = scenario_name(year, removed)
        if solved_network_path(scenario).exists():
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
