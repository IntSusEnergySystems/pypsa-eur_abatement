# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Write one config and one scenario file for each TMAC planning year.

The year config does not set a CO2 budget, so the reference keeps the default
PyPSA budget (a fraction of 1990). The priced reference and the exclusions
set that budget to null. Their carbon price is filled in after the reference
solve. Costs follow that planning year's technology-data file. The thirteen
runs of a year therefore share one cost file.
"""

from __future__ import annotations

import csv

from tmac.common import (
    CONFIG_DIR,
    COUNTRIES,
    EXCLUSIONS,
    SCENARIO_DIR,
    TECHNOLOGY_DATA_VERSION,
    TMAC_DIR,
    YEARS,
    config_path,
    dump_text,
    dump_yaml,
    exclusion_name,
    priced_name,
    reference_name,
    scenario_path,
)


def build_config(year: int) -> dict:
    return {
        "foresight": "overnight",
        "planning_horizons": [year],
        "countries": list(COUNTRIES),
        "snapshots": {"start": "2013-01-01 00:00", "end": "2013-12-31 23:00"},
        "costs": {
            "year": year,
            "emission_prices": {"enable": False, "co2": 0.0},
        },
        "sector": {"conventional_generation": {"OCGT": "gas", "CCGT": "gas", "coal": "coal", "oil": "oil"}},
        # Lists replace the default list, so the whole generator list is repeated.
        "electricity": {
            "extendable_carriers": {
                "Generator": [
                    "solar",
                    "solar-hsat",
                    "onwind",
                    "offwind-ac",
                    "offwind-dc",
                    "offwind-float",
                    "OCGT",
                    "CCGT",
                    "nuclear",
                ],
            },
        },
        "atlite": {"default_cutout": "europe-2013-sarah3-era5"},
        "clustering": {
            "mode": "administrative",
            "administrative": {"level": 0},
            "temporal": {"averaging": "6h", "segmentation": False, "representative": False},
        },
        "solving": {
            "options": {
                "noisy_costs": False,
                "load_shedding": {"enable": True},
                "model_kwargs": {"solver_dir": "resources/tmac/solver-tmp"},
            },
            "solver_options": {"gurobi-default": {"threads": 8}},
        },
        "tmac": {"enable": True, "co2_price": None, "exclude": None},
        "data": {"costs": {"source": "archive", "version": TECHNOLOGY_DATA_VERSION}},
        "run": {
            "prefix": "tmac",
            "name": "all",
            "scenarios": {"enable": True, "file": f"tmac/scenarios/{year}.yaml"},
            "shared_resources": {"policy": "base"},
            "default_target_rule": "all",
        },
    }


def _priced_block(exclude: str | None) -> dict:
    return {
        "co2_budget": {"upper": None, "lower": None},
        "tmac": {"enable": True, "co2_price": None, "exclude": exclude},
    }


def build_scenarios(year: int) -> dict:
    scenarios = {reference_name(year): {}}
    scenarios[priced_name(year)] = _priced_block(None)
    for key, label, _title in EXCLUSIONS:
        scenarios[exclusion_name(year, label)] = _priced_block(key)
    return scenarios


def with_shadow_price(scenarios: dict, price: float) -> dict:
    """Copy ``scenarios`` and store ``price`` on every run except the reference."""
    updated = {}
    for name, block in scenarios.items():
        copied = dict(block)
        if not str(name).endswith("-REF"):
            tmac = dict(copied.get("tmac") or {})
            tmac["co2_price"] = float(price)
            tmac["enable"] = True
            copied["tmac"] = tmac
        updated[name] = copied
    return updated


def write_year(year: int) -> None:
    header = (
        f"# Technology marginal abatement costs for planning year {year}.\n"
        "# The reference keeps the default PyPSA CO2 budget, a fraction of 1990.\n"
        "# The priced reference and the eleven exclusions have no CO2 constraint.\n"
        "# Their carbon price is written here after the reference has been solved.\n"
        "# Costs, demand, weather and the network stay fixed across the thirteen runs.\n"
        "# Existing AC lines and DC links may expand by 50%, except in NO-TRANSMISSION.\n"
        f"# Technology costs come from the {year} technology-data file.\n"
        "# Nuclear may expand above today's fleet. The nuclear exclusion freezes that.\n"
        f"#   pixi run tmac-year year={year}\n"
    )
    path = config_path(year)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(header + dump_text(build_config(year)), encoding="utf-8")
    dump_yaml(scenario_path(year), build_scenarios(year))


def write_matrix() -> None:
    path = TMAC_DIR / "scenario_matrix.csv"
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["year", "scenario", "role", "exclude"])
        for year in YEARS:
            writer.writerow([year, reference_name(year), "reference", ""])
            writer.writerow([year, priced_name(year), "priced", ""])
            for key, label, _title in EXCLUSIONS:
                writer.writerow([year, exclusion_name(year, label), "exclusion", key])


def write_historic() -> None:
    """One 2025 scenario: historic capacity, no new investment, no CO2 limit."""
    from tmac.common import HISTORIC_NAME, HISTORIC_YEAR

    config = build_config(HISTORIC_YEAR)
    config["tmac"] = {
        "enable": True,
        "co2_price": None,
        "exclude": None,
        "freeze_investment": True,
    }
    config["run"]["scenarios"]["file"] = f"tmac/scenarios/{HISTORIC_YEAR}.yaml"
    header = (
        f"# Historic {HISTORIC_YEAR} system for the horizon abatement charts.\n"
        "# One run. No CO2 constraint and no carbon price.\n"
        "# Transmission cannot expand. Hydrogen, CO2 networks, electrolysis,\n"
        "# synthetic fuels, heat pumps and carbon capture stay closed.\n"
        "# Ammonia, methanol and hydrogen demands are removed.\n"
        "# Ammonia and methanol carriers are absent.\n"
        "# Oil and the other existing carrier supplies stay available.\n"
        "# Countries, weather year and the 6 hour step match the other TMAC runs.\n"
        "#   pixi run tmac-historic\n"
    )
    path = config_path(HISTORIC_YEAR)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(header + dump_text(config), encoding="utf-8")
    scenario = {
        HISTORIC_NAME: {
            "co2_budget": {"upper": None, "lower": None},
            "tmac": {
                "enable": True,
                "co2_price": None,
                "exclude": None,
                "freeze_investment": True,
            },
        }
    }
    dump_yaml(scenario_path(HISTORIC_YEAR), scenario)
    print(f"Wrote {path.name} and {scenario_path(HISTORIC_YEAR).name}.", flush=True)


def main() -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    SCENARIO_DIR.mkdir(parents=True, exist_ok=True)
    for year in YEARS:
        write_year(year)
    write_matrix()
    print(f"Wrote TMAC configs for {', '.join(str(year) for year in YEARS)}.")


if __name__ == "__main__":
    main()
