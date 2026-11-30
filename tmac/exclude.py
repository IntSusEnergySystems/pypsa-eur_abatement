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
}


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


def _freeze(table, carriers: tuple[str, ...], nominal: str, extendable: str, maximum: str, minimum: str) -> int:
    if table is None or len(table) == 0 or "carrier" not in table.columns:
        return 0
    chosen = table.index[table["carrier"].isin(carriers)]
    if len(chosen) == 0:
        return 0
    installed = _installed(table, chosen, nominal, minimum, extendable)
    table.loc[chosen, nominal] = installed
    if extendable in table.columns:
        table.loc[chosen, extendable] = False
    if maximum in table.columns:
        table.loc[chosen, maximum] = installed
    if minimum in table.columns:
        table.loc[chosen, minimum] = installed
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


def exclude_technology(network, name: str) -> int:
    """Stop new investment in ``name``. Returns how many components were frozen."""
    key = str(name).strip().lower()
    if key not in TECHNOLOGIES:
        known = ", ".join(sorted(TECHNOLOGIES))
        raise ValueError(f"Unknown technology {name!r}. Expected one of: {known}.")

    spec = TECHNOLOGIES[key]
    frozen = 0
    frozen += _freeze(network.generators, spec.get("generators", ()), "p_nom", "p_nom_extendable", "p_nom_max", "p_nom_min")
    frozen += _freeze(network.links, spec.get("links", ()), "p_nom", "p_nom_extendable", "p_nom_max", "p_nom_min")
    frozen += _freeze(network.storage_units, spec.get("storage_units", ()), "p_nom", "p_nom_extendable", "p_nom_max", "p_nom_min")
    frozen += _freeze(network.stores, spec.get("stores", ()), "e_nom", "e_nom_extendable", "e_nom_max", "e_nom_min")
    if frozen == 0:
        raise ValueError(f"No components found for technology {key!r}.")
    logger.info(
        "Froze new investment on %s components for %s. Existing capacity stays.",
        frozen,
        key,
    )
    return frozen
