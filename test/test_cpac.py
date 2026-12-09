# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

import pandas as pd
import pytest

from cpac.common import PRICES
from cpac.figures import figure_curve
from cpac.generate import build_config, build_scenarios
from cpac.stack import attribute


def test_the_ladder_starts_below_zero_and_does_not_touch_smac():
    assert PRICES[0] < 0
    assert 0 in PRICES
    config = build_config(2030)
    assert "smac" not in config
    assert config["cpac"]["enable"] is True
    assert config["run"]["prefix"] == "cpac"
    assert config["solving"]["options"]["model_kwargs"]["solver_dir"] == "resources/cpac/solver-tmp"
    scenarios = build_scenarios(2030)
    assert "2030-CPAC-m50" in scenarios
    assert "2030-CPAC-0" in scenarios
    block = scenarios["2030-CPAC-m50"]
    assert block["co2_budget"]["upper"] is None
    assert "exclude" not in block["cpac"]
    assert block["cpac"]["co2_price"] == -50
    assert "smac" not in block


def test_bands_sum_to_the_fall_in_the_atmosphere_store():
    baseline = {
        "store": 100.0,
        "carriers": pd.Series({"Power": 80.0, "Heat pumps": 20.0}),
        "generation": {"Onshore wind": 0.0, "Solar": 0.0, "Offshore wind": 0.0, "Nuclear": 0.0},
    }
    current = {
        "store": 40.0,
        "carriers": pd.Series({"Power": 30.0, "Heat pumps": 10.0}),
        "generation": {"Onshore wind": 10.0, "Solar": 0.0, "Offshore wind": 0.0, "Nuclear": 0.0},
    }
    bands = attribute(baseline, current)
    assert sum(bands.values()) == pytest.approx(60.0)
    assert bands["Onshore wind"] > 0
    assert bands["Heat pumps"] == pytest.approx(10.0)


def test_the_curve_can_cross_below_zero(tmp_path):
    rows = []
    for price, store, solar in ((-50, 500.0, 0.0), (0, 300.0, 200.0), (200, -40.0, 300.0)):
        for name, reduction in (("Solar", solar), ("DAC", max(0.0, -store))):
            rows.append({"price": price, "technology": name, "reduction_mt": reduction, "store_mt": store})
    path = tmp_path / "figure_price_curve_2030.png"
    figure_curve(pd.DataFrame(rows), 2030, path)
    assert path.stat().st_size > 0
