# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

import math

import pandas as pd

from smac.common import LABELS, TECHNOLOGIES, coalition_path, scenario_name
from smac.generate import build_config, build_scenarios
from smac.metrics import abatement_cost, contributions
from smac.permutations import PERMUTATION_COUNT, coalitions, combined_removals, removal_orders
from smac.price import configured_co2_price


def test_removal_orders_are_ten_full_permutations():
    orders = removal_orders()
    assert len(orders) == PERMUTATION_COUNT == 10
    assert len(set(orders)) == 10
    for order in orders:
        assert sorted(order) == sorted(TECHNOLOGIES)
        assert len(order) == 11


def test_combined_removals_skip_the_single_exclusions():
    orders = removal_orders()
    removals = combined_removals(orders)
    singles = set()
    intermediates = set()
    for order in orders:
        removed = []
        for step, technology in enumerate(order, start=1):
            removed.append(technology)
            key = frozenset(removed)
            if step == 1:
                singles.add(key)
            elif step < len(order):
                intermediates.add(key)
    assert singles
    assert all(len(item) == 1 for item in singles)
    assert len(intermediates) <= 10 * 9
    assert intermediates.issubset(set(removals))
    assert not singles.intersection(removals)
    assert all(len(item) >= 2 for item in removals)
    assert frozenset(TECHNOLOGIES) in removals
    assert set(LABELS) == set(TECHNOLOGIES)


def test_single_removals_reuse_an_existing_network():
    priced = coalition_path(2030, frozenset())
    solar = coalition_path(2030, frozenset({"solar"}))
    pair = coalition_path(2030, frozenset({"solar", "batteries"}))
    assert priced.parts[-3:] == ("2030-PRICE", "networks", "solved_2030.nc")
    assert priced.parts[-4] in {"smac", "tmac"}
    assert solar.parts[-3:] == ("2030-NO-SOLAR", "networks", "solved_2030.nc")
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


def test_scenarios_cover_the_reference_and_the_coalitions():
    config = build_config(2030)
    assert "tmac" not in config
    assert config["run"]["prefix"] == "smac"
    assert config["solving"]["options"]["model_kwargs"]["solver_dir"] == "resources/smac/solver-tmp"
    scenarios = build_scenarios(2030, price=87.0)
    assert scenarios["2030-REF"] == {}
    assert scenarios["2030-PRICE"]["smac"]["exclude"] == []
    assert scenarios["2030-NO-SOLAR"]["smac"]["exclude"] == ["solar"]
    removed = combined_removals()[0]
    block = scenarios[scenario_name(2030, removed)]
    assert "tmac" not in block
    assert block["co2_budget"]["upper"] is None
    assert block["smac"]["exclude"] == sorted(removed)
    assert block["smac"]["co2_price"] == 87.0


def test_served_demand_subtracts_load_shedding():
    import pypsa

    from smac.system import served_mwh

    network = pypsa.Network()
    network.set_snapshots(pd.date_range("2030-01-01", periods=2, freq="h"))
    network.snapshot_weightings.loc[:, :] = 1.0
    network.add("Bus", "heat")
    network.add("Load", "home", bus="heat", carrier="rural heat", p_set=10.0)
    network.add("Generator", "shed", bus="heat", carrier="load", p_nom=5.0)
    network.generators_t.p["shed"] = [4.0, 4.0]
    served = served_mwh(network, network.loads.index)
    assert served == 12.0


def test_reference_priced_figure(tmp_path, monkeypatch):
    from smac.figures import figure_reference_priced
    import smac.figures as figures

    monkeypatch.setattr(figures, "FIGURE_DIR", tmp_path)
    frame = pd.DataFrame(
        [
            {
                "system": "Reference",
                "capital_bn": 80.0,
                "operating_bn": 40.0,
                "emissions_mt": 900.0,
                "industry_twh": 1000.0,
                "buildings_twh": 1400.0,
                "transport_twh": 700.0,
                "aviation_twh": 200.0,
                "shipping_twh": 150.0,
                "shadow_eur_per_t": 62.6,
                "carbon_price_eur_per_t": 62.6,
            },
            {
                "system": "Priced",
                "capital_bn": 95.0,
                "operating_bn": 30.0,
                "emissions_mt": 850.0,
                "industry_twh": 1000.0,
                "buildings_twh": 1400.0,
                "transport_twh": 700.0,
                "aviation_twh": 200.0,
                "shipping_twh": 150.0,
                "shadow_eur_per_t": 62.6,
                "carbon_price_eur_per_t": 62.6,
            },
        ]
    )
    figure_reference_priced(frame, 2030)
    path = tmp_path / "figure_reference_priced_2030.png"
    assert path.stat().st_size > 0


def test_carbon_price_readers_stay_on_the_enabled_study():
    assert configured_co2_price({"smac": {"enable": True, "co2_price": 7}}) == 7
    assert configured_co2_price({"cpac": {"enable": True, "co2_price": -50}}) == -50
    assert configured_co2_price({}) is None
    assert pd.isna(abatement_cost(float("nan"), 2.0))
