# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

import pandas as pd
import pytest

from cpac.common import PRICES
from cpac.figures import figure_capacity, figure_curve
from cpac.generate import build_config, build_scenarios
from cpac.series import group_name
from cpac.stack import attribute, wedge_name
from smac.colors import color


def test_the_ladder_starts_below_zero_and_does_not_touch_smac():
    assert PRICES[0] < 0
    assert 0 in PRICES
    config = build_config(2030)
    assert "smac" not in config
    assert config["cpac"]["enable"] is True
    assert config["run"]["prefix"] == "cpac"
    assert config["solving"]["options"]["model_kwargs"]["solver_dir"] == "resources/cpac/solver-tmp"
    assert config["solving"]["solver"]["options"] == "gurobi-numeric-focus"
    focus = config["solving"]["solver_options"]["gurobi-numeric-focus"]
    assert focus["NumericFocus"] == 3
    assert focus["method"] == 2
    assert focus["crossover"] == 0
    assert focus["BarHomogeneous"] == 1
    assert focus["BarConvTol"] == 1.0e-05
    assert focus["FeasibilityTol"] == 0.0001
    assert focus["OptimalityTol"] == 0.0001
    assert focus["ObjScale"] == -0.5
    assert focus["threads"] == 8
    assert focus["Seed"] == 123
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


def test_boiler_savings_are_credited_to_heat_pumps():
    baseline = {
        "store": 200.0,
        "carriers": pd.Series({"Oil boilers": 80.0, "Gas boilers": 20.0, "SMR": 30.0}),
        "generation": {"Onshore wind": 0.0, "Solar": 0.0, "Offshore wind": 0.0, "Nuclear": 0.0},
        "heat_pumps": 0.0,
        "electrolysis": 0.0,
    }
    current = {
        "store": 70.0,
        "carriers": pd.Series({"Oil boilers": 10.0, "Gas boilers": 0.0, "SMR": 5.0}),
        "generation": {"Onshore wind": 0.0, "Solar": 0.0, "Offshore wind": 0.0, "Nuclear": 0.0},
        "heat_pumps": 100.0,
        "electrolysis": 40.0,
    }
    bands = attribute(baseline, current)
    assert sum(bands.values()) == pytest.approx(130.0)
    assert bands["Heat pumps"] == pytest.approx(90.0 * 130.0 / 115.0)
    assert bands["Electrolysis"] == pytest.approx(25.0 * 130.0 / 115.0)
    assert "Oil boilers" not in bands
    assert "Gas boilers" not in bands


def test_electric_boilers_take_their_share_of_extra_heat():
    baseline = {
        "store": 100.0,
        "carriers": pd.Series({"Oil boilers": 40.0}),
        "generation": {"Onshore wind": 0.0, "Solar": 0.0, "Offshore wind": 0.0, "Nuclear": 0.0},
        "heat_pumps": 10.0,
        "electric_boilers": 10.0,
        "electrolysis": 0.0,
    }
    current = {
        "store": 60.0,
        "carriers": pd.Series({"Oil boilers": 0.0}),
        "generation": {"Onshore wind": 0.0, "Solar": 0.0, "Offshore wind": 0.0, "Nuclear": 0.0},
        "heat_pumps": 40.0,
        "electric_boilers": 20.0,
        "electrolysis": 0.0,
    }
    bands = attribute(baseline, current)
    assert sum(bands.values()) == pytest.approx(40.0)
    assert bands["Heat pumps"] == pytest.approx(30.0)
    assert bands["Electric boilers"] == pytest.approx(10.0)


def test_boilers_and_fuels_leave_the_other_group():
    assert wedge_name("rural oil boiler") == "Oil boilers"
    assert wedge_name("urban central gas boiler") == "Gas boilers"
    assert wedge_name("oil refining") == "Oil refining"
    assert wedge_name("SMR CC") == "SMR"
    assert wedge_name("electrobiofuels") == "Synthetic fuels"
    assert wedge_name("solid biomass for industry CC") == "BECCS"
    assert wedge_name("urban central solid biomass CHP CC") == "BECCS"
    assert wedge_name("biogas to gas") == "Biomass"
    assert color("BECCS") == color("CO2 sequestration")
    assert color("Electric boilers") == "#386cb0"
    assert color("Solar") == color("solar")
    assert color("Onshore wind") == color("onwind")
    assert color("Oil boilers") == color("Oil")
    assert color("Gas boilers") == color("Gas")


def test_the_curve_can_cross_below_zero(tmp_path):
    rows = []
    for price, store, solar in ((-50, 500.0, 0.0), (0, 300.0, 200.0), (200, -40.0, 300.0)):
        for name, reduction in (("Solar", solar), ("DAC", max(0.0, -store))):
            rows.append({"price": price, "technology": name, "reduction_mt": reduction, "store_mt": store})
    path = tmp_path / "figure_price_curve_2030.png"
    figure_curve(pd.DataFrame(rows), 2030, path)
    assert path.stat().st_size > 0


def test_cost_groups_follow_the_carrier_name():
    assert group_name("Onshore Wind") == "Onshore wind"
    assert group_name("oil primary") == "Oil"
    assert group_name("solid biomass for industry CC") == "BECCS"
    assert group_name("urban decentral resistive heater") == "Electric boilers"
    assert group_name("Combined-Cycle Gas") == "Gas plants"


def test_capacity_figure(tmp_path):
    frame = pd.DataFrame(
        [
            {"price": -50, "technology": "Solar", "capacity_gw": 100.0},
            {"price": 700, "technology": "Solar", "capacity_gw": 400.0},
            {"price": -50, "technology": "Heat pumps", "capacity_gw": 20.0},
            {"price": 700, "technology": "Heat pumps", "capacity_gw": 80.0},
        ]
    )
    path = tmp_path / "figure_capacity_2030.png"
    figure_capacity(frame, 2030, path)
    assert path.stat().st_size > 0
