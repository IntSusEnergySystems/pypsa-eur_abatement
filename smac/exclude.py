# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Block new investment in one technology and leave the installed fleet.

An extendable component carries today's capacity as its nominal lower bound.
That capacity stays online. The component can no longer grow. A component
that was already fixed is left at its nominal capacity.
"""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)

# Component attribute -> carrier names. Solar thermal, electric-vehicle
# batteries and vehicle-to-grid are not part of these groups.
TECHNOLOGIES: dict[str, dict[str, tuple[str, ...]]] = {
    "solar": {"generators": ("solar", "solar rooftop", "solar-hsat")},
    "onwind": {"generators": ("onwind",)},
    "offwind": {"generators": ("offwind-ac", "offwind-dc", "offwind-float")},
    "nuclear": {"generators": ("nuclear",), "links": ("nuclear",)},
    "batteries": {
        "stores": ("battery", "home battery"),
        "storage_units": ("battery",),
        "links": (
            "battery charger",
            "battery discharger",
            "home battery charger",
            "home battery discharger",
        ),
    },
    "electrolysis": {"links": ("H2 Electrolysis",)},
    "renovation": {"generators": ("retrofitting",)},
    # Existing AC lines and DC links. A new corridor with no capacity stays closed.
    "transmission": {"lines": True, "links": ("DC",)},
    # New pipelines, pipelines converted from gas, and hydrogen stores, together.
    "hydrogen": {
        "links": ("H2 pipeline", "H2 pipeline retrofitted"),
        "stores": ("H2 Store",),
    },
    "co2": {"links": ("CO2 pipeline",)},
    # Building and district heat pumps. The carrier name contains "heat pump".
    "heatpumps": {"link_contains": ("heat pump",)},
    "dac": {"links": ("DAC",)},
}

# When transmission stays available, each existing line may grow by half.
TRANSMISSION_EXPANSION = 1.5


def _installed(table, chosen, nominal: str, minimum: str, extendable: str):
    """Capacity that is already built.

    Extendable assets store that fleet on the lower bound. Fixed assets
    store it on the nominal capacity.
    """
    installed = table.loc[chosen, nominal].astype(float)
    if extendable in table.columns and minimum in table.columns:
        can_grow = table.loc[chosen, extendable].fillna(False).astype(bool)
        floor = table.loc[chosen, minimum].astype(float)
        installed = installed.mask(can_grow, floor)
    return installed.fillna(0.0)


def _freeze_rows(table, chosen, nominal: str, extendable: str, maximum: str, minimum: str) -> int:
    if table is None or len(chosen) == 0:
        return 0
    installed = _installed(table, chosen, nominal, minimum, extendable)
    table.loc[chosen, nominal] = installed
    if extendable not in table.columns:
        table[extendable] = False
    table.loc[chosen, extendable] = False
    if maximum not in table.columns:
        table[maximum] = installed
    table.loc[chosen, maximum] = installed
    if minimum not in table.columns:
        table[minimum] = installed
    table.loc[chosen, minimum] = installed
    return int(len(chosen))


def _freeze(table, carriers: tuple[str, ...], nominal: str, extendable: str, maximum: str, minimum: str) -> int:
    if table is None or len(table) == 0 or "carrier" not in table.columns or not carriers:
        return 0
    chosen = table.index[table["carrier"].isin(carriers)]
    return _freeze_rows(table, chosen, nominal, extendable, maximum, minimum)


def _expand_rows(table, chosen, nominal: str, extendable: str, maximum: str, minimum: str, factor: float) -> int:
    """Let assets with today's capacity grow to ``factor`` times that capacity.

    A component with nothing installed stays closed. Expansion is a share of
    the fleet that is already there, not a licence to open an empty corridor.
    """
    if table is None or len(chosen) == 0:
        return 0
    installed = _installed(table, chosen, nominal, minimum, extendable)
    if extendable not in table.columns:
        table[extendable] = False
    if maximum not in table.columns:
        table[maximum] = installed
    if minimum not in table.columns:
        table[minimum] = installed
    grow = installed > 0
    hold = ~grow
    if bool(grow.any()):
        growing = installed.index[grow]
        table.loc[growing, maximum] = installed.loc[growing] * factor
        table.loc[growing, minimum] = installed.loc[growing]
        table.loc[growing, extendable] = True
    if bool(hold.any()):
        closed = installed.index[hold]
        table.loc[closed, nominal] = 0.0
        table.loc[closed, maximum] = 0.0
        table.loc[closed, minimum] = 0.0
        table.loc[closed, extendable] = False
    return int(len(chosen))


def allow_nuclear_expansion(network) -> int:
    """Allow nuclear to grow above the installed fleet.

    Today's capacity stays as the lower bound. Where the upper bound is not
    already above that fleet, it is removed. The nuclear exclusion freezes
    this growth again.
    """
    opened = 0
    for table, nominal, extendable, minimum, maximum in (
        (getattr(network, "generators", None), "p_nom", "p_nom_extendable", "p_nom_min", "p_nom_max"),
        (getattr(network, "links", None), "p_nom", "p_nom_extendable", "p_nom_min", "p_nom_max"),
    ):
        if table is None or len(table) == 0 or "carrier" not in table.columns:
            continue
        if extendable not in table.columns:
            continue
        chosen = table.index[table["carrier"] == "nuclear"]
        if len(chosen) == 0:
            continue
        table.loc[chosen, extendable] = True
        if maximum in table.columns:
            installed = table.loc[chosen, nominal].astype(float)
            if minimum in table.columns:
                floor = table.loc[chosen, minimum].astype(float)
                installed = installed.clip(lower=floor)
            cap = table.loc[chosen, maximum].astype(float)
            blocked = chosen[~(cap > installed).to_numpy()]
            if len(blocked):
                table.loc[blocked, maximum] = float("inf")
        opened += int(len(chosen))
    if opened:
        logger.info("Opened nuclear expansion on %s components.", opened)
    return opened


def allow_transmission_expansion(network) -> int:
    """Cap every existing AC line and DC link at 50% above today's capacity."""
    opened = 0
    lines = getattr(network, "lines", None)
    if lines is not None and len(lines):
        opened += _expand_rows(
            lines, lines.index, "s_nom", "s_nom_extendable", "s_nom_max", "s_nom_min", TRANSMISSION_EXPANSION
        )
    links = getattr(network, "links", None)
    if links is not None and len(links) and "carrier" in links.columns:
        direct = links.index[links["carrier"] == "DC"]
        opened += _expand_rows(
            links, direct, "p_nom", "p_nom_extendable", "p_nom_max", "p_nom_min", TRANSMISSION_EXPANSION
        )
    if opened:
        logger.info(
            "Limited AC and DC expansion to 50%% above today's capacity on %s components.",
            opened,
        )
    return opened


def _beccs_rows(network) -> list:
    """Biomass and biogas links that capture CO2. Fossil capture stays open."""
    links = getattr(network, "links", None)
    if links is None or len(links) == 0 or "carrier" not in links.columns:
        return []
    chosen = []
    for name, carrier in links["carrier"].astype(str).items():
        text = carrier.casefold()
        captured = " cc" in text or text.endswith(" cc")
        biomass = "biomass" in text or "biogas" in text or "bioliquid" in text
        if captured and biomass:
            chosen.append(name)
    return chosen


def _links_containing(network, fragments: tuple[str, ...]):
    links = getattr(network, "links", None)
    if links is None or len(links) == 0 or "carrier" not in links.columns or not fragments:
        return []
    chosen = []
    for name, carrier in links["carrier"].items():
        text = str(carrier)
        if any(fragment in text for fragment in fragments):
            chosen.append(name)
    return chosen


def exclude_technology(network, name: str, planning_year: int | None = None, resource_dir=None) -> int:
    """Stop new investment in ``name``. Returns how many components were changed."""
    key = str(name).strip().lower()
    if key == "efficiency":
        from smac.performance import apply_reference_efficiencies

        if planning_year is None:
            raise ValueError("Efficiency removal needs the planning year.")
        changed = apply_reference_efficiencies(network, int(planning_year))
        if changed == 0:
            raise ValueError("No components found for technology 'efficiency'.")
        return changed
    if key == "industry":
        from smac.performance import apply_industry_baseline

        if planning_year is None or resource_dir is None:
            raise ValueError("Industrial-efficiency removal needs the planning year and the run directory.")
        changed = apply_industry_baseline(network, int(planning_year), resource_dir)
        if changed == 0:
            raise ValueError("No components found for technology 'industry'.")
        return changed
    if key == "ev":
        from smac.transport import apply_ice_vehicles

        if planning_year is None:
            raise ValueError("Electric-vehicle removal needs the planning year.")
        return apply_ice_vehicles(network, int(planning_year))
    if key == "beccs":
        frozen = _freeze_rows(
            network.links,
            _beccs_rows(network),
            "p_nom",
            "p_nom_extendable",
            "p_nom_max",
            "p_nom_min",
        )
        if frozen == 0:
            raise ValueError("No components found for technology 'beccs'.")
        logger.info("Froze new investment on %s components for beccs. Existing capacity stays.", frozen)
        return frozen
    if key not in TECHNOLOGIES:
        known = ", ".join(sorted([*TECHNOLOGIES, "beccs", "efficiency", "industry", "ev"]))
        raise ValueError(f"Unknown technology {name!r}. Expected one of: {known}.")

    spec = TECHNOLOGIES[key]
    frozen = 0
    frozen += _freeze(network.generators, spec.get("generators", ()), "p_nom", "p_nom_extendable", "p_nom_max", "p_nom_min")
    frozen += _freeze(network.links, spec.get("links", ()), "p_nom", "p_nom_extendable", "p_nom_max", "p_nom_min")
    frozen += _freeze_rows(
        network.links,
        _links_containing(network, spec.get("link_contains", ())),
        "p_nom",
        "p_nom_extendable",
        "p_nom_max",
        "p_nom_min",
    )
    frozen += _freeze(network.storage_units, spec.get("storage_units", ()), "p_nom", "p_nom_extendable", "p_nom_max", "p_nom_min")
    frozen += _freeze(network.stores, spec.get("stores", ()), "e_nom", "e_nom_extendable", "e_nom_max", "e_nom_min")
    if spec.get("lines"):
        lines = getattr(network, "lines", None)
        if lines is not None and len(lines):
            frozen += _freeze_rows(lines, lines.index, "s_nom", "s_nom_extendable", "s_nom_max", "s_nom_min")
    if frozen == 0:
        raise ValueError(f"No components found for technology {key!r}.")
    logger.info(
        "Froze new investment on %s components for %s. Existing capacity stays.",
        frozen,
        key,
    )
    return frozen


def _without_rows(table, skip: set[str]):
    if table is None or len(table) == 0:
        return []
    chosen = []
    carriers = table["carrier"].astype(str) if "carrier" in table.columns else None
    for name in table.index:
        if str(name) in skip:
            continue
        if carriers is not None and carriers.at[name] in skip:
            continue
        chosen.append(name)
    return chosen


# Technologies that are not part of the 2025 system. Oil, gas, coal, biomass
# and the other carrier supplies stay open. So do boilers, conventional
# plants and the process-emissions vent.
_FUTURE_LINK_CARRIERS = frozenset(
    {
        "H2 pipeline",
        "H2 pipeline retrofitted",
        "CO2 pipeline",
        "H2 Electrolysis",
        "H2 Fuel Cell",
        "H2 turbine",
        "Haber-Bosch",
        "ammonia cracker",
        "Fischer-Tropsch",
        "Sabatier",
        "methanolisation",
        "electrobiofuels",
        "biomass to liquid",
        "DAC",
    }
)
_FUTURE_STORE_CARRIERS = frozenset(
    {
        "H2 Store",
        "co2 sequestered",
        "co2 stored",
        "ammonia store",
    }
)


def _future_names(table, named: frozenset[str]):
    """Rows for technologies that the 2025 run must not build.

    Carbon-capture carriers end in ``CC``. Heat pumps are matched by name.
    The process-emissions vent does not end in ``CC`` and stays open.
    """
    if table is None or len(table) == 0 or "carrier" not in table.columns:
        return []
    carrier = table["carrier"].astype(str)
    chosen = carrier.isin(named) | carrier.str.contains("heat pump", case=False) | carrier.str.endswith(" CC")
    return table.index[chosen]


def _ammonia_or_methanol(values) -> "pd.Series":
    """True for ammonia, methanol and Haber-Bosch labels."""
    import pandas as pd

    text = pd.Series(values).astype(str).str.casefold()
    return (
        text.str.contains("ammonia")
        | text.str.contains("methanol")
        | text.str.contains("haber-bosch")
        | text.eq("nh3")
        | text.str.contains(" nh3")
    )


def remove_ammonia_and_methanol(network) -> int:
    """Drop ammonia and methanol demand, supply and buses from the 2025 run."""
    removed = 0
    component_tables = (
        ("Load", "loads"),
        ("Generator", "generators"),
        ("Link", "links"),
        ("Store", "stores"),
        ("StorageUnit", "storage_units"),
    )
    for component, table_name in component_tables:
        table = getattr(network, table_name, None)
        if table is None or len(table) == 0 or "carrier" not in table.columns:
            continue
        names = table.index[_ammonia_or_methanol(table["carrier"]).to_numpy()]
        if len(names):
            network.remove(component, names)
            removed += len(names)
    buses = getattr(network, "buses", None)
    if buses is not None and len(buses):
        names = buses.index[_ammonia_or_methanol(buses["carrier"]).to_numpy()]
        bus_ids = set(map(str, names))
        for component, table_name in component_tables:
            table = getattr(network, table_name, None)
            if table is None or len(table) == 0 or not bus_ids:
                continue
            ports = [column for column in table.columns if column == "bus" or str(column).startswith("bus")]
            if not ports:
                continue
            mask = False
            for column in ports:
                mask = mask | table[column].astype(str).isin(bus_ids)
            attached = table.index[mask.to_numpy()]
            if len(attached):
                network.remove(component, attached)
                removed += len(attached)
        if len(names):
            network.remove("Bus", names)
            removed += len(names)
    if removed:
        logger.info("Removed %s ammonia and methanol components from the 2025 run.", removed)
    return removed


def _hydrogen_demand(values) -> "pd.Series":
    """True for industrial and transport hydrogen demand labels."""
    import pandas as pd

    text = pd.Series(values).astype(str).str.casefold()
    return text.str.contains("hydrogen") | text.str.contains("h2")


def remove_hydrogen_demands(network) -> int:
    """Drop hydrogen demand from the 2025 run.

    Industrial hydrogen is a fixed injection, and with hydrogen use and
    storage closed it cannot leave the bus. The hydrogen buses and steam
    reforming stay.
    """
    loads = getattr(network, "loads", None)
    if loads is None or len(loads) == 0 or "carrier" not in loads.columns:
        return 0
    names = loads.index[_hydrogen_demand(loads["carrier"]).to_numpy()]
    if len(names) == 0:
        return 0
    network.remove("Load", names)
    logger.info("Removed %s hydrogen demands from the 2025 run.", len(names))
    return len(names)


def freeze_all_investment(network) -> int:
    """Keep the 2025 system on technologies that already exist.

    Existing AC lines and DC links stay at today's capacity, so the grid
    cannot expand. Hydrogen pipelines, the CO2 network, electrolysis,
    synthetic fuels, heat pumps, carbon capture and CO2 sequestration
    cannot be built. Oil and the other carrier supplies stay available,
    and so does the process-emissions vent. Ammonia, methanol and hydrogen
    demands are removed. Ammonia and methanol are not part of the 2025 run.
    """
    frozen = 0
    links = getattr(network, "links", None)
    frozen += _freeze_rows(
        links,
        _future_names(links, _FUTURE_LINK_CARRIERS),
        "p_nom",
        "p_nom_extendable",
        "p_nom_max",
        "p_nom_min",
    )
    if links is not None and len(links) and "carrier" in links.columns:
        transmission = links.index[links["carrier"].astype(str).eq("DC")]
        frozen += _freeze_rows(
            links,
            transmission,
            "p_nom",
            "p_nom_extendable",
            "p_nom_max",
            "p_nom_min",
        )
    stores = getattr(network, "stores", None)
    frozen += _freeze_rows(
        stores,
        _future_names(stores, _FUTURE_STORE_CARRIERS),
        "e_nom",
        "e_nom_extendable",
        "e_nom_max",
        "e_nom_min",
    )
    lines = getattr(network, "lines", None)
    if lines is not None and len(lines):
        frozen += _freeze_rows(lines, lines.index, "s_nom", "s_nom_extendable", "s_nom_max", "s_nom_min")
    remove_ammonia_and_methanol(network)
    remove_hydrogen_demands(network)
    if frozen:
        logger.info("Froze 2025 transmission and future technologies on %s components.", frozen)
    return frozen
