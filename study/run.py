# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Solve one study and write all three result sets.

The planning years are 2030, 2040 and 2050. Each year solves the reference,
the priced system and the eleven single exclusions, then writes the system
marginal abatement costs. The priced run also writes the technology-specific
costs. Those same networks are the first steps of every Shapley order. This
command then solves the remaining coalitions and writes the Shapley costs.
The comparison of the three costs is written by ``python -m study.postprocess``.

The region is the EU without Cyprus and Malta, plus the United Kingdom,
Norway and Switzerland. While transmission is available, each existing AC
line and DC link may expand by 50%. Removing transmission freezes both.

    pixi run study
    pixi run study-year year=2030
    pixi run study-report
    pixi run study-compare

This does not start unless invoked.
"""

from __future__ import annotations

import argparse
import os
import sys
import tempfile
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from smac.common import YEARS as SMAC_YEARS  # noqa: E402
from tmac.common import YEARS as TMAC_YEARS  # noqa: E402


def _year_argument(value: str) -> int:
    text = value.split("=", 1)[-1]
    try:
        year = int(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"expected a planning year, got {value!r}") from exc
    if year not in TMAC_YEARS:
        raise argparse.ArgumentTypeError(
            f"{year} is not one of {', '.join(str(item) for item in TMAC_YEARS)}"
        )
    return year


def _write_reports(years: list[int]) -> None:
    from smac.postprocess import write_available
    from tmac.run import write_year_outputs

    for year in years:
        from tmac.common import priced_name, solved_network_path

        if not solved_network_path(priced_name(year)).exists():
            print(f"Leave {year} post-processing: priced network is not solved.", flush=True)
            continue
        from tsmac.run import write_year as write_technology_specific

        write_technology_specific(year)
        write_year_outputs(year)
    shapley_years = [year for year in years if year in SMAC_YEARS]
    if shapley_years:
        write_available(shapley_years)
    from study.postprocess import write as write_comparison

    write_comparison(years)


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
        default=os.environ.get("STUDY_CORES", os.environ.get("TMAC_CORES", "all")),
        help="Cores passed to snakemake. Default: all, or STUDY_CORES.",
    )
    parser.add_argument(
        "--report",
        action="store_true",
        help="Write the three result sets from networks that are already solved.",
    )
    args = parser.parse_args()
    years = args.year or list(TMAC_YEARS)
    if args.report:
        _write_reports(years)
        print("\nStudy report finished.", flush=True)
        return

    from smac.generate import write_orders
    from smac.generate import write_year as write_smac_year
    from smac.run import solve_year as solve_smac_year
    from tmac.generate import main as write_tmac
    from tmac.run import solve_year as solve_tmac_year

    write_tmac()
    write_orders()
    with tempfile.TemporaryDirectory(prefix="study-run-") as tmp:
        directory = Path(tmp)
        for year in years:
            solve_tmac_year(year, args.cores, directory)
            if year in SMAC_YEARS:
                write_smac_year(year)
                solve_smac_year(year, args.cores, directory)
    from smac.postprocess import write_available

    shapley_years = [year for year in years if year in SMAC_YEARS]
    if shapley_years:
        write_available(shapley_years)
    from study.postprocess import write as write_comparison

    write_comparison(years)
    print("\nStudy finished.", flush=True)


if __name__ == "__main__":
    main()
