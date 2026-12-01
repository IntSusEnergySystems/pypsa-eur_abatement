# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

import math

import pandas as pd

from smac.common import TECHNOLOGIES, coalition_path, scenario_name
from smac.generate import build_config, build_scenarios
from smac.metrics import abatement_cost, contributions
from smac.permutations import coalitions, combined_removals, removal_orders
from smac.price import configured_co2_price
from tmac.price import configured_co2_price as tmac_price


ORDERS = (
    ("solar", "nuclear", "renovation", "batteries", "onwind", "electrolysis", "offwind"),
    ("onwind", "offwind", "renovation", "solar", "electrolysis", "nuclear", "batteries"),
    ("offwind", "solar", "renovation", "batteries", "nuclear", "onwind", "electrolysis"),
    ("nuclear", "renovation", "offwind", "batteries", "onwind", "solar", "electrolysis"),
    ("renovation", "electrolysis", "nuclear", "solar", "batteries", "onwind", "offwind"),
)


def test_removal_orders_are_the_fixed_sample():
    assert removal_orders() == ORDERS
    for order in removal_orders():
        assert sorted(order) == sorted(TECHNOLOGIES)


def test_combined_removals_skip_the_tmac_coalitions():
    removals = combined_removals()
    assert len(removals) == 24
    assert all(len(item) >= 2 for item in removals)
    assert frozenset(TECHNOLOGIES) in removals


def test_single_removals_point_at_tmac_networks():
    priced = coalition_path(2030, frozenset())
    solar = coalition_path(2030, frozenset({"solar"}))
    pair = coalition_path(2030, frozenset({"solar", "batteries"}))
    assert priced.parts[-4:] == ("tmac", "2030-PRICE", "networks", "solved_2030.nc")
    assert solar.parts[-4:] == ("tmac", "2030-NO-SOLAR", "networks", "solved_2030.nc")
    assert pair.parts[-4] == "smac"
    assert scenario_name(2030, frozenset({"solar", "batteries"})) == "2030-SMAC-batteries+solar"


def test_abatement_cost_uses_the_conventional_sign():
    # Removing the technology raises cost and emissions, so keeping it saves both.
    assert abatement_cost(45.2e9, 19.1e6) == -45.2e9 / 19.1e6
    # Removing it saves money and raises emissions, so keeping it is a positive cost.
    assert abatement_cost(-45.0e9, 19.0e6) == 45.0e9 / 19.0e6
    assert math.isnan(abatement_cost(10.0, 0.0))


def test_contributions_average_the_removal_paths():
    full = frozenset()
    solar = frozenset({"solar"})
    both = frozenset({"solar", "batteries"})
    batteries = frozenset({"batteries"})
    costs = {full: 100.0, solar: 130.0, batteries: 110.0, both: 150.0}
    emissions = {full: 10.0, solar: 20.0, batteries: 12.0, both: 30.0}
    orders = (("solar", "batteries"), ("batteries", "solar"))
    frame = contributions(costs, emissions, orders).set_index("technology")
    # Solar's two marginal costs are 30 and 40. The emissions marginals are 10 and 18.
    assert frame.at["solar", "phi_cost"] == 35.0
    assert frame.at["solar", "phi_emissions_t"] == 14.0
    assert frame.at["solar", "abatement_eur_per_t"] == -35.0 / 14.0
    assert frame["phi_cost"].sum() == costs[both] - costs[full]
    assert frame["phi_emissions_t"].sum() == emissions[both] - emissions[full]
    assert list(coalitions(("solar", "batteries"))) == [full, solar, both]


def test_scenarios_do_not_enable_tmac():
    config = build_config(2030)
    assert "tmac" not in config
    assert config["run"]["prefix"] == "smac"
    assert config["solving"]["options"]["model_kwargs"]["solver_dir"] == "resources/smac/solver-tmp"
    scenarios = build_scenarios(2030, price=87.0)
    assert len(scenarios) == 24
    block = scenarios["2030-SMAC-nuclear+solar"]
    assert "tmac" not in block
    assert block["co2_budget"]["upper"] is None
    assert block["smac"]["exclude"] == ["nuclear", "solar"]
    assert block["smac"]["co2_price"] == 87.0


def test_carbon_price_readers_stay_separate():
    assert tmac_price({"tmac": {"enable": True, "co2_price": 42}}) == 42
    assert tmac_price({"smac": {"enable": True, "co2_price": 7}}) is None
    assert configured_co2_price({"smac": {"enable": True, "co2_price": 7}}) == 7
    assert configured_co2_price({"tmac": {"enable": True, "co2_price": 42}}) is None
    assert configured_co2_price({}) is None
    assert pd.isna(abatement_cost(float("nan"), 2.0))
