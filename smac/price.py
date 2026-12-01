# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Carbon price for an SMAC coalition.

The price is the TMAC reference shadow price for that planning year. It is
copied into the SMAC scenario file. This module does not read or write a
TMAC result.
"""

from __future__ import annotations


def configured_co2_price(config: dict) -> float | None:
    """Return the SMAC carbon price, or None when this run is not an SMAC run."""
    smac = config.get("smac") or {}
    if not smac.get("enable"):
        return None
    price = smac.get("co2_price", None)
    if price is None:
        return None
    return float(price)
