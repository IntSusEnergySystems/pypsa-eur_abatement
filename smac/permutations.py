# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Fifteen removal orders, shared by every SMAC planning year.

Each order removes all fifteen technologies, one at a time. The orders are a
fixed-seed sample. The same sample is used in 2030, 2040 and 2050.
"""

from __future__ import annotations

import random

from smac.common import TECHNOLOGIES

SEED = 20260301
PERMUTATION_COUNT = 15


def removal_orders(count: int = PERMUTATION_COUNT, seed: int = SEED) -> tuple[tuple[str, ...], ...]:
    """Return ``count`` distinct permutations of the fifteen technologies."""
    if count < 1:
        raise ValueError("Select at least one permutation.")
    pool = list(TECHNOLOGIES)
    if count > _factorial(len(pool)):
        raise ValueError(f"Only {_factorial(len(pool))} permutations exist.")
    generator = random.Random(seed)
    chosen: list[tuple[str, ...]] = []
    seen: set[tuple[str, ...]] = set()
    while len(chosen) < count:
        order = pool[:]
        generator.shuffle(order)
        key = tuple(order)
        if key in seen:
            continue
        seen.add(key)
        chosen.append(key)
    return tuple(chosen)


def coalitions(order: tuple[str, ...] | list[str]) -> list[frozenset[str]]:
    """Removed-technology sets along one order, from nothing removed to all removed."""
    removed: list[str] = []
    sets = [frozenset()]
    for technology in order:
        removed.append(technology)
        sets.append(frozenset(removed))
    return sets


def combined_removals(orders: tuple[tuple[str, ...], ...] | None = None) -> tuple[frozenset[str], ...]:
    """Sets of at least two frozen technologies that still need a solve."""
    found: list[frozenset[str]] = []
    seen: set[frozenset[str]] = set()
    for order in orders or removal_orders():
        removed: list[str] = []
        for technology in order:
            removed.append(technology)
            if len(removed) < 2:
                continue
            key = frozenset(removed)
            if key in seen:
                continue
            seen.add(key)
            found.append(key)
    return tuple(found)


def _factorial(number: int) -> int:
    value = 1
    for item in range(2, number + 1):
        value *= item
    return value
