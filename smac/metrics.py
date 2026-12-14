# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Shapley contributions and the conventional abatement cost.

``C(S)`` is the annual resource cost when the technologies in ``S`` are
available, and ``E(S)`` is annual atmosphere CO2. Removing ``i`` from ``S``
contributes:

    delta_cost = C(S without i) - C(S)
    delta_emissions = E(S without i) - E(S)

A positive cost contribution means the technology lowers resource cost. A
positive emissions contribution means it lowers emissions. The reported
abatement cost uses the opposite ratio, so a negative value means the
technology cuts emissions and also lowers resource cost:

    AC = -(average delta_cost) / (average delta_emissions)
"""

from __future__ import annotations

import math

import pandas as pd

from smac.common import LABELS, TECHNOLOGIES
from smac.permutations import coalitions, removal_orders


def abatement_cost(phi_cost: float, phi_emissions: float) -> float:
    """EUR per tonne. NaN when the emissions contribution is zero."""
    if phi_emissions == 0.0 or not math.isfinite(phi_emissions) or not math.isfinite(phi_cost):
        return math.nan
    return -float(phi_cost) / float(phi_emissions)


def contributions(
    costs: dict[frozenset[str], float],
    emissions: dict[frozenset[str], float],
    orders: tuple[tuple[str, ...], ...] | None = None,
) -> pd.DataFrame:
    """Average marginal contributions of each technology over the removal orders.

    ``costs`` and ``emissions`` are keyed by the set of technologies whose new
    investment is frozen. An empty set is the fully available system.
    """
    sequences = orders or removal_orders()
    marginals: dict[str, list[tuple[float, float]]] = {key: [] for key in TECHNOLOGIES}
    detail = []
    for index, order in enumerate(sequences, start=1):
        sets = coalitions(order)
        for position, technology in enumerate(order):
            available = sets[position]
            without = sets[position + 1]
            delta_cost = float(costs[without]) - float(costs[available])
            delta_emissions = float(emissions[without]) - float(emissions[available])
            marginals[technology].append((delta_cost, delta_emissions))
            detail.append(
                {
                    "permutation": index,
                    "position": position + 1,
                    "technology": technology,
                    "removed": "+".join(sorted(without)),
                    "delta_cost": delta_cost,
                    "delta_emissions_t": delta_emissions,
                }
            )
    rows = []
    for technology in TECHNOLOGIES:
        samples = marginals[technology]
        if not samples:
            rows.append(
                {
                    "technology": technology,
                    "label": LABELS[technology],
                    "phi_cost": math.nan,
                    "phi_emissions_t": math.nan,
                    "abatement_eur_per_t": math.nan,
                    "permutations": 0,
                }
            )
            continue
        phi_cost = sum(item[0] for item in samples) / len(samples)
        phi_emissions = sum(item[1] for item in samples) / len(samples)
        rows.append(
            {
                "technology": technology,
                "label": LABELS[technology],
                "phi_cost": phi_cost,
                "phi_emissions_t": phi_emissions,
                "abatement_eur_per_t": abatement_cost(phi_cost, phi_emissions),
                "permutations": len(samples),
            }
        )
    frame = pd.DataFrame(rows)
    frame.attrs["marginals"] = pd.DataFrame(detail)
    return frame
