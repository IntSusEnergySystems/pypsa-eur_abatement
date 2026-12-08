# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

"""Solve the single 2025 historic run.

The run has no CO2 limit. Transmission cannot expand, and technologies
that are not part of the 2025 system cannot be built. Oil and the other
existing carrier supplies stay available.
It uses the same 28 countries, 2013 weather and 6 hour snapshots as the
2030, 2040 and 2050 study. It does not solve those years.

    pixi run tmac-historic

This does not start unless invoked.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tmac.common import HISTORIC_NAME, HISTORIC_YEAR  # noqa: E402
from tmac.generate import write_historic  # noqa: E402


def main() -> None:
    from tmac.run import solve_scenario

    write_historic()
    cores = os.environ.get("TMAC_CORES", "all")
    with tempfile.TemporaryDirectory(prefix="tmac-historic-") as tmp:
        solve_scenario(HISTORIC_YEAR, HISTORIC_NAME, cores, Path(tmp))
    print(f"\n{HISTORIC_NAME} finished.", flush=True)


if __name__ == "__main__":
    main()
