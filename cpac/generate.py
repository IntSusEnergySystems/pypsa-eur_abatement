# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Write one CPAC config per planning year. This does not solve anything."""

from __future__ import annotations

from cpac.common import CONFIG_DIR, PRICES, SCENARIO_DIR, YEARS, config_path, dump_yaml, scenario_name, scenario_path
from smac.common import dump_text
from smac.generate import build_config as smac_config


def build_config(year: int) -> dict:
    config = smac_config(year)
    config.pop("smac", None)
    config["solving"]["options"]["model_kwargs"]["solver_dir"] = "resources/cpac/solver-tmp"
    config["cpac"] = {"enable": True, "co2_price": None}
    config["run"] = {
        "prefix": "cpac",
        "name": "all",
        "scenarios": {"enable": True, "file": f"cpac/scenarios/{year}.yaml"},
        "shared_resources": {"policy": "base"},
        "default_target_rule": "all",
    }
    return config


def build_scenarios(year: int) -> dict:
    scenarios = {}
    for price in PRICES:
        scenarios[scenario_name(year, price)] = {
            "co2_budget": {"upper": None, "lower": None},
            "cpac": {"enable": True, "co2_price": int(price)},
        }
    return scenarios


def write_year(year: int) -> None:
    path = config_path(year)
    path.parent.mkdir(parents=True, exist_ok=True)
    header = (
        f"# Carbon-price abatement curve for planning year {year}.\n"
        "# One fully available system at each carbon price. No technology is frozen.\n"
        "# Negative prices pay the system to emit and set the high baseline.\n"
        "# AC and DC lines may expand by 50%. There is no CO2 cap.\n"
        f"#   pixi run cpac-year year={year}\n"
    )
    path.write_text(header + dump_text(build_config(year)), encoding="utf-8")
    dump_yaml(scenario_path(year), build_scenarios(year))
    print(f"Wrote {path.name} and {scenario_path(year).name}.", flush=True)


def main() -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    SCENARIO_DIR.mkdir(parents=True, exist_ok=True)
    for year in YEARS:
        write_year(year)


if __name__ == "__main__":
    main()
