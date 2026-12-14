# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Write the SMAC config: reference, priced system, exclusions and coalitions.

The reference keeps the default CO2 budget. Every other scenario removes that
budget and uses the reference shadow price. There is no separate TMAC study.
"""

from __future__ import annotations

import csv

from smac.common import (
    CONFIG_DIR,
    COUNTRIES,
    EXCLUSIONS,
    RESULTS_DIR,
    SCENARIO_DIR,
    SMAC_DIR,
    TECHNOLOGY_DATA_VERSION,
    YEARS,
    config_path,
    dump_text,
    dump_yaml,
    exclusion_name,
    locate_network,
    priced_name,
    reference_name,
    scenario_name,
    scenario_path,
)
from smac.permutations import combined_removals, removal_orders
from smac.price import read_shadow_price

# Barrier, no crossover, loose tolerances. Both studies select this set.
NUMERIC_FOCUS = {
    "NumericFocus": 3,
    "method": 2,
    "crossover": 0,
    "BarHomogeneous": 1,
    "BarConvTol": 1.0e-05,
    "FeasibilityTol": 0.0001,
    "OptimalityTol": 0.0001,
    "ObjScale": -0.5,
    "threads": 8,
    "Seed": 123,
}


def build_config(year: int) -> dict:
    return {
        "foresight": "overnight",
        "planning_horizons": [year],
        "countries": list(COUNTRIES),
        "snapshots": {"start": "2013-01-01 00:00", "end": "2013-12-31 23:00"},
        "costs": {"year": year, "emission_prices": {"enable": False, "co2": 0.0}},
        "sector": {"conventional_generation": {"OCGT": "gas", "CCGT": "gas", "coal": "coal", "oil": "oil"}},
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
                "model_kwargs": {"solver_dir": "resources/smac/solver-tmp"},
            },
            "solver": {"name": "gurobi", "options": "gurobi-numeric-focus"},
            "solver_options": {"gurobi-numeric-focus": dict(NUMERIC_FOCUS)},
        },
        "smac": {"enable": True, "co2_price": None, "exclude": []},
        "data": {"costs": {"source": "archive", "version": TECHNOLOGY_DATA_VERSION}},
        "run": {
            "prefix": "smac",
            "name": "all",
            "scenarios": {"enable": True, "file": f"smac/scenarios/{year}.yaml"},
            "shared_resources": {"policy": "base"},
            "default_target_rule": "all",
        },
    }


def _priced_block(exclude: str | None, price: float | None) -> dict:
    return {
        "co2_budget": {"upper": None, "lower": None},
        "smac": {
            "enable": True,
            "co2_price": None if price is None else float(price),
            "exclude": [] if exclude is None else [exclude],
        },
    }


def carbon_price(year: int) -> float | None:
    """Shadow price of the solved reference, if that network exists."""
    path = locate_network(reference_name(year))
    if not path.exists():
        return None
    return read_shadow_price(path)


def build_scenarios(year: int, price: float | None = None) -> dict:
    """Reference, priced system, sixteen exclusions and the combined removals."""
    scenarios = {reference_name(year): {}}
    scenarios[priced_name(year)] = _priced_block(None, price)
    for key, label, _title in EXCLUSIONS:
        scenarios[exclusion_name(year, label)] = _priced_block(key, price)
    for removed in combined_removals():
        scenarios[scenario_name(year, removed)] = _priced_block(None, price)
        scenarios[scenario_name(year, removed)]["smac"]["exclude"] = sorted(removed)
    return scenarios


def with_shadow_price(scenarios: dict, price: float) -> dict:
    """Store ``price`` on every scenario except the reference."""
    updated = {}
    for name, block in scenarios.items():
        copied = dict(block)
        if not str(name).endswith("-REF"):
            smac = dict(copied.get("smac") or {"enable": True, "exclude": []})
            smac["co2_price"] = float(price)
            smac["enable"] = True
            copied["smac"] = smac
        updated[name] = copied
    return updated


def write_inventory() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    path = SMAC_DIR / "coalitions.csv"
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["year", "removed", "network"])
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
                    from smac.common import coalition_path

                    writer.writerow([year, "+".join(sorted(item)), coalition_path(year, item)])
    print(f"Wrote {path}.", flush=True)


def write_year(year: int) -> None:
    price = carbon_price(year)
    path = config_path(year)
    path.parent.mkdir(parents=True, exist_ok=True)
    price_line = (
        f"# The carbon price is the {year} reference shadow price, {price:.6g} EUR/t.\n"
        if price is not None
        else "# The carbon price is written after the reference solve.\n"
    )
    header = (
        f"# Shapley abatement costs for planning year {year}.\n"
        "# The reference keeps the default PyPSA CO2 budget.\n"
        "# The priced system, the sixteen exclusions and the combined removals have no CO2 cap.\n"
        "# New investment in the named technologies is frozen. Existing plants stay.\n"
        "# AC and DC lines may expand by 50% unless transmission is frozen.\n"
        f"{price_line}"
        "#   pixi run smac-year year={year}\n".replace("{year}", str(year))
    )
    path.write_text(header + dump_text(build_config(year)), encoding="utf-8")
    dump_yaml(scenario_path(year), build_scenarios(year, price))
    print(f"Wrote {path.name} and {scenario_path(year).name}.", flush=True)


def write_orders() -> None:
    rows = []
    for index, order in enumerate(removal_orders(), start=1):
        rows.append({"permutation": index, "order": list(order)})
    path = SMAC_DIR / "permutations.yaml"
    dump_yaml(path, {"construction": "GF(16): (row * 2) + step", "permutations": rows})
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
