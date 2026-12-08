# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

import math

import pandas as pd
import pytest

from tmac.common import EXCLUSIONS
from tsmac.common import TECHNOLOGIES
from tsmac.metrics import abatement_cost, replacement, reported_abatement_cost


def test_every_study_technology_has_a_benchmark():
    assert [item["technology"] for item in TECHNOLOGIES] == [key for key, _label, _title in EXCLUSIONS]
    assert all(item["fossil"] for item in TECHNOLOGIES)


def test_output_below_one_terawatt_hour_is_reported_as_zero():
    assert reported_abatement_cost(0.04e6, 1077.0) == 0.0
    assert reported_abatement_cost(1.0e6, -55.0) == pytest.approx(-55.0)


def test_abatement_cost_sign():
    saving = abatement_cost(30.0, 50.0, 0.0, 20.0e6)
    assert saving == pytest.approx((30.0 - 50.0) / 20.0e6)
    extra = abatement_cost(80.0, 50.0, 0.0, 20.0e6)
    assert extra == pytest.approx((80.0 - 50.0) / 20.0e6)
    assert math.isnan(abatement_cost(10.0, 10.0, 5.0, 5.0))


def _costs():
    frame = pd.DataFrame(
        {
            "efficiency": {"CCGT": 0.5, "SMR": 0.8, "gas": 1.0},
            "capital_cost": {"CCGT": 87_600.0, "SMR": 8_760.0, "gas": 0.0},
            "marginal_cost": {"CCGT": 40.0, "SMR": 0.0, "gas": 20.0},
            "VOM": {"CCGT": 4.0, "SMR": 1.0, "gas": 0.0},
            "fuel": {"CCGT": 0.0, "SMR": 0.0, "gas": 20.0},
            "CO2 intensity": {"CCGT": 0.0, "SMR": 0.0, "gas": 0.2},
        }
    )
    return frame


def test_ccgt_replacement_uses_output_capital_and_marginal_cost():
    plant = replacement(_costs(), "CCGT", energy_mwh=8_760.0, hours=8_760.0)
    assert plant["output_mw"] == pytest.approx(1.0)
    assert plant["cost"] == pytest.approx(87_600.0 + 40.0 * 8_760.0)
    assert plant["emissions_t"] == pytest.approx(8_760.0 / 0.5 * 0.2)


def test_smr_replacement_costs_capital_on_the_gas_input():
    plant = replacement(_costs(), "SMR", energy_mwh=8_760.0, hours=8_760.0)
    gas_mwh = 8_760.0 / 0.8
    assert plant["cost"] == pytest.approx(8_760.0 * (gas_mwh / 8_760.0) + 20.0 * gas_mwh + 1.0 * 8_760.0)
    assert plant["emissions_t"] == pytest.approx(gas_mwh * 0.2)
