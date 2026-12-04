# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Write SMAC configs for the combined technology removals.

The priced system and the eleven single removals are not rewritten. They stay
in TMAC, and they use the same 50% transmission cap as these coalitions.
This file lists coalitions that freeze two or more of the eleven technologies,
including the one coalition in which all eleven are frozen. Each one uses
that year's TMAC reference shadow price and no CO2 cap.
"""

from __future__ import annotations

import csv

from smac.common import (
    CONFIG_DIR,
    RESULTS_DIR,
    SCENARIO_DIR,
    SMAC_DIR,
    YEARS,
    coalition_path,
    config_path,
    dump_yaml,
    scenario_name,
    scenario_path,
)
from smac.permutations import SEED, combined_removals, removal_orders
from tmac.common import dump_text
from tmac.common import load_yaml as load_tmac_yaml
from tmac.common import priced_name, scenario_path as tmac_scenario_path
from tmac.generate import build_config as tmac_build_config


def carbon_price(year: int) -> float:
    """Shadow price already stored on the TMAC priced scenario."""
    data = load_tmac_yaml(tmac_scenario_path(year))
    price = (data.get(priced_name(year)) or {}).get("tmac", {}).get("co2_price")
    if price is None:
        raise SystemExit(
            f"{year} has no TMAC carbon price. Solve the TMAC reference before generating SMAC."
        )
    return float(price)


def build_config(year: int) -> dict:
    """Overnight settings of the TMAC year, aimed at the SMAC scenario file."""
    config = tmac_build_config(year)
    config.pop("tmac", None)
    config["solving"]["options"]["model_kwargs"]["solver_dir"] = "resources/smac/solver-tmp"
    config["smac"] = {"enable": True, "co2_price": None, "exclude": []}
    config["run"] = {
        "prefix": "smac",
        "name": "all",
        "scenarios": {"enable": True, "file": f"smac/scenarios/{year}.yaml"},
        "shared_resources": {"policy": "base"},
        "default_target_rule": "all",
    }
    return config


def build_scenarios(year: int, price: float | None = None) -> dict:
    """One scenario per combined removal. The carbon price is fixed for the year."""
    charged = carbon_price(year) if price is None else float(price)
    scenarios = {}
    for removed in combined_removals():
        scenarios[scenario_name(year, removed)] = {
            "co2_budget": {"upper": None, "lower": None},
            "smac": {
                "enable": True,
                "co2_price": charged,
                "exclude": sorted(removed),
            },
        }
    return scenarios


def write_inventory() -> None:
    """List every coalition a permutation needs, including those read from TMAC."""
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    path = SMAC_DIR / "coalitions.csv"
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["year", "removed", "source", "network"])
        for year in YEARS:
            seen: set[frozenset[str]] = set()
            for order in removal_orders():
                removed: set[str] = set()
                sets = [frozenset()]
                for technology in order:
                    removed.add(technology)
                    sets.append(frozenset(removed))
                for item in sets:
                    if item in seen:
                        continue
                    seen.add(item)
                    source = "smac" if len(item) >= 2 else "tmac"
                    writer.writerow([year, "+".join(sorted(item)), source, coalition_path(year, item)])
    print(f"Wrote {path}.", flush=True)


def write_year(year: int) -> None:
    path = config_path(year)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        price = carbon_price(year)
    except SystemExit as exc:
        header = (
            f"# Shapley abatement costs for planning year {year}.\n"
            "# The scenario list is written after the TMAC reference shadow price exists.\n"
            f"# {exc}\n"
        )
        path.write_text(header + dump_text(build_config(year)), encoding="utf-8")
        scenario_path(year).write_text(f"# {exc}\n{{}}\n", encoding="utf-8")
        print(str(exc), flush=True)
        return
    header = (
        f"# Shapley abatement costs for planning year {year}.\n"
        "# Combined removals only. The priced system and the single exclusions stay in TMAC.\n"
        "# New investment in the named technologies is frozen. Existing plants stay.\n"
        "# AC and DC lines may expand by 50% unless transmission is one of the frozen groups.\n"
        f"# The carbon price is the {year} TMAC reference shadow price, {price:.6g} EUR/t.\n"
        "# There is no CO2 cap. The carbon payment is not part of the resource cost.\n"
        f"#   pixi run study-year year={year}\n"
    )
    path.write_text(header + dump_text(build_config(year)), encoding="utf-8")
    dump_yaml(scenario_path(year), build_scenarios(year, price))
    print(f"Wrote {path.name} and {scenario_path(year).name}.", flush=True)


def write_orders() -> None:
    rows = []
    for index, order in enumerate(removal_orders(), start=1):
        rows.append({"permutation": index, "order": list(order)})
    path = SMAC_DIR / "permutations.yaml"
    dump_yaml(path, {"seed": SEED, "permutations": rows})
    print(f"Wrote {path.name}.", flush=True)


def main() -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    SCENARIO_DIR.mkdir(parents=True, exist_ok=True)
    write_orders()
    for year in YEARS:
        write_year(year)
    write_inventory()


if __name__ == "__main__":
    main()
