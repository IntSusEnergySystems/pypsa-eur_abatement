# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Sixteen removal orders, shared by every SMAC planning year.

The orders are the Latin square ``L[row][step] = (row * 2) + step`` in
GF(16), with modulus ``x^4 + x + 1``. Each technology is removed once at
each step, from nothing else removed yet through everything else already
removed. Orders share coalitions. A shared set is solved once, because cost
and emissions depend only on which technologies are frozen. This square has
172 coalitions plus the reference, and 256 marginals.
"""

from __future__ import annotations

from smac.common import TECHNOLOGIES

PERMUTATION_COUNT = 16


def removal_orders() -> tuple[tuple[str, ...], ...]:
    """Return the sixteen Latin-square removal orders."""
    technologies = tuple(TECHNOLOGIES)
    if len(technologies) != PERMUTATION_COUNT:
        raise ValueError("The Latin square is built for sixteen technologies.")
    orders = []
    for row in range(PERMUTATION_COUNT):
        symbols = tuple(_gf16_mul(row, 2) ^ column for column in range(PERMUTATION_COUNT))
        orders.append(tuple(technologies[symbol] for symbol in symbols))
    return tuple(orders)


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


def _gf16_mul(left: int, right: int) -> int:
    """Multiply in GF(16) with modulus ``x^4 + x + 1``."""
    product = 0
    while right:
        if right & 1:
            product ^= left
        left <<= 1
        if left & 0b10000:
            left ^= 0b10011
        right >>= 1
    return product
