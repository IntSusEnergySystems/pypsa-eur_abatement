# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Paths, countries and scenario names for the Shapley study.

The reference, the priced system and the sixteen single exclusions belong to
this study. Coalitions that freeze two or more technologies are solved here
as well. A network that was already solved under the old ``results/tmac``
prefix is still read, so those runs are not repeated.
"""

from __future__ import annotations

from pathlib import Path

import yaml

# YAML 1.1 reads these words as booleans. "NO" is Norway.
_YAML_BOOL = {"yes", "no", "true", "false", "on", "off", "y", "n"}


class _Dumper(yaml.SafeDumper):
    pass


def _represent_str(dumper, data: str):
    if data.lower() in _YAML_BOOL:
        return dumper.represent_scalar("tag:yaml.org,2002:str", data, style="'")
    return yaml.representer.SafeRepresenter.represent_str(dumper, data)


_Dumper.add_representer(str, _represent_str)

ROOT = Path(__file__).resolve().parents[1]
SMAC_DIR = ROOT / "smac"
CONFIG_DIR = SMAC_DIR / "config"
SCENARIO_DIR = SMAC_DIR / "scenarios"
RESULTS_DIR = SMAC_DIR / "results"
RESULTS_PREFIX = "smac"
LEGACY_PREFIX = "tmac"

YEARS = [2030, 2040, 2050]

# EU without Cyprus and Malta, plus the United Kingdom, Norway and Switzerland.
COUNTRIES = [
    "AT", "BE", "BG", "CH", "CZ", "DE", "DK", "EE", "ES", "FI", "FR", "GB",
    "GR", "HR", "HU", "IE", "IT", "LT", "LU", "LV", "NL", "NO", "PL", "PT",
    "RO", "SE", "SI", "SK",
]

TECHNOLOGY_DATA_VERSION = "v0.16.0"
ATMOSPHERE_BUS = "co2 atmosphere"
ATMOSPHERE_STORE = "co2 atmosphere"

EXCLUSIONS = (
    ("solar", "NO-SOLAR", "No solar"),
    ("onwind", "NO-ONWIND", "No onshore wind"),
    ("offwind", "NO-OFFWIND", "No offshore wind"),
    ("nuclear", "NO-NUCLEAR", "No nuclear"),
    ("batteries", "NO-BATTERIES", "No batteries"),
    ("electrolysis", "NO-ELECTROLYSIS", "No electrolysis"),
    ("renovation", "NO-RENOVATION", "No renovation"),
    ("transmission", "NO-TRANSMISSION", "No transmission"),
    ("hydrogen", "NO-HYDROGEN", "No hydrogen network"),
    ("co2", "NO-CO2", "No CO2 network"),
    ("heatpumps", "NO-HEATPUMPS", "No heat pumps"),
    ("dac", "NO-DAC", "No DAC"),
    ("beccs", "NO-BECCS", "No BECCS"),
    ("efficiency", "NO-EFFICIENCY", "No efficiency gains"),
    ("industry", "NO-INDUSTRY", "No industrial efficiency"),
    ("ev", "NO-EV", "No electric vehicles"),
)

TECHNOLOGIES = tuple(key for key, _label, _title in EXCLUSIONS)
EXCLUSION_LABEL = {key: label for key, label, _title in EXCLUSIONS}
LABELS = {
    "solar": "Solar",
    "onwind": "Onshore wind",
    "offwind": "Offshore wind",
    "nuclear": "Nuclear",
    "batteries": "Batteries",
    "electrolysis": "Electrolysis",
    "renovation": "Renovation",
    "transmission": "Transmission",
    "hydrogen": "Hydrogen network",
    "co2": "CO2 network",
    "heatpumps": "Heat pumps",
    "dac": "DAC",
    "beccs": "BECCS",
    "efficiency": "Efficiency",
    "industry": "Industrial efficiency",
    "ev": "Electric vehicles",
}


def reference_name(year: int) -> str:
    return f"{year}-REF"


def priced_name(year: int) -> str:
    return f"{year}-PRICE"


def exclusion_name(year: int, label: str) -> str:
    return f"{year}-{label}"


def base_scenario_names(year: int) -> list[str]:
    """Reference, priced system and the sixteen single exclusions."""
    names = [reference_name(year), priced_name(year)]
    names.extend(exclusion_name(year, label) for _key, label, _title in EXCLUSIONS)
    return names


def config_path(year: int) -> Path:
    return CONFIG_DIR / f"config.{year}.yaml"


def scenario_path(year: int) -> Path:
    return SCENARIO_DIR / f"{year}.yaml"


def scenario_name(year: int, removed: frozenset[str] | set[str]) -> str:
    """Name of a combined-removal scenario. Single removals use the base names."""
    if len(removed) < 2:
        raise ValueError("Combined scenarios freeze at least two technologies.")
    keys = "+".join(sorted(removed))
    return f"{year}-SMAC-{keys}"


def solved_network_path(name: str, prefix: str = RESULTS_PREFIX) -> Path:
    year = int(str(name).split("-", 1)[0])
    return ROOT / "results" / prefix / name / "networks" / f"solved_{year}.nc"


def locate_network(name: str) -> Path:
    """Prefer the SMAC result and fall back to a network already solved as TMAC."""
    preferred = solved_network_path(name)
    if preferred.exists():
        return preferred
    legacy = solved_network_path(name, LEGACY_PREFIX)
    if legacy.exists():
        return legacy
    return preferred


def coalition_path(year: int, removed: frozenset[str] | set[str]) -> Path:
    """Solved network for the technologies in ``removed`` being frozen."""
    frozen = frozenset(removed)
    unknown = frozen.difference(TECHNOLOGIES)
    if unknown:
        raise ValueError(f"Unknown technology {sorted(unknown)!r}.")
    if not frozen:
        return locate_network(priced_name(year))
    if len(frozen) == 1:
        key = next(iter(frozen))
        return locate_network(exclusion_name(year, EXCLUSION_LABEL[key]))
    return locate_network(scenario_name(year, frozen))


def load_yaml(path: Path) -> dict:
    with path.open(encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    if not isinstance(data, dict):
        raise ValueError(f"{path} did not contain a mapping.")
    return data


def dump_text(data: dict) -> str:
    return yaml.dump(data, Dumper=_Dumper, sort_keys=False, default_flow_style=False)


def dump_yaml(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(dump_text(data), encoding="utf-8")
