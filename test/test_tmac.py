# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

import math

import pandas as pd
import pypsa
import pytest
import yaml

from tmac.common import ROOT, config_path, load_yaml, scenario_names, scenario_path
from tmac.exclude import allow_nuclear_expansion, exclude_technology
from tmac.figures import write_figures
from tmac.generate import build_config, build_scenarios, with_shadow_price
from tmac.metrics import annual_co2_tonnes, mac_table, marginal_abatement_cost
from tmac.price import add_co2_price, configured_co2_price, read_shadow_price
from tmac.run import _selector


def test_exclude_blocks_new_investment_and_keeps_the_installed_fleet():
    network = pypsa.Network()
    network.add("Bus", "electricity")
    network.add("Bus", "battery bus", carrier="battery")
    network.add("Bus", "home battery bus", carrier="home battery")
    network.add("Bus", "ev bus", carrier="EV battery")
    network.add("Generator", "DE solar", bus="electricity", carrier="solar", p_nom=80, p_nom_min=80, p_nom_extendable=True, p_nom_max=500)
    network.add("Generator", "DE rooftop", bus="electricity", carrier="solar rooftop", p_nom=0, p_nom_min=0, p_nom_extendable=True, p_nom_max=400)
    network.add("Generator", "DE onwind", bus="electricity", carrier="onwind", p_nom=40, p_nom_min=40, p_nom_extendable=True, p_nom_max=900)
    network.add("Generator", "DE nuclear", bus="electricity", carrier="nuclear", p_nom=100, p_nom_min=100, p_nom_extendable=True, p_nom_max=300)
    network.add("Generator", "FR nuclear", bus="electricity", carrier="nuclear", p_nom=50, p_nom_min=50, p_nom_extendable=False, p_nom_max=0)
    network.add("Store", "DE battery", bus="battery bus", carrier="battery", e_nom=30, e_nom_min=30, e_nom_extendable=True, e_nom_max=100)
    network.add("Store", "DE home battery", bus="home battery bus", carrier="home battery", e_nom=0, e_nom_min=0, e_nom_extendable=True, e_nom_max=20)
    network.add("Store", "DE EV battery", bus="ev bus", carrier="EV battery", e_nom=60, e_nom_extendable=True)
    network.add("Link", "DE battery charger", bus0="electricity", bus1="battery bus", carrier="battery charger", p_nom=0, p_nom_min=0, p_nom_extendable=True, p_nom_max=50)
    network.add("Link", "DE home battery discharger", bus0="home battery bus", bus1="electricity", carrier="home battery discharger", p_nom=4, p_nom_extendable=False)
    network.add("Link", "DE V2G", bus0="ev bus", bus1="electricity", carrier="V2G", p_nom=15, p_nom_extendable=True)
    network.add("Link", "DE H2 Electrolysis", bus0="electricity", bus1="electricity", carrier="H2 Electrolysis", p_nom=20, p_nom_min=20, p_nom_extendable=True, p_nom_max=80)
    network.add("Generator", "DE retrofitting", bus="electricity", carrier="retrofitting", p_nom=0, p_nom_min=0, p_nom_extendable=True, p_nom_max=7)
    network.add("StorageUnit", "DE battery unit", bus="electricity", carrier="battery", p_nom=9, p_nom_extendable=False)

    assert exclude_technology(network, "solar") == 2
    assert network.generators.loc["DE solar", "p_nom"] == 80
    assert network.generators.loc["DE solar", "p_nom_max"] == 80
    assert not network.generators.loc["DE solar", "p_nom_extendable"]
    assert network.generators.loc["DE rooftop", "p_nom"] == 0
    assert network.generators.loc["DE rooftop", "p_nom_max"] == 0
    assert not network.generators.loc["DE rooftop", "p_nom_extendable"]
    assert network.generators.loc["DE onwind", "p_nom"] == 40
    assert network.generators.loc["DE onwind", "p_nom_extendable"]

    exclude_technology(network, "batteries")
    assert network.stores.loc["DE battery", "e_nom"] == 30
    assert network.stores.loc["DE battery", "e_nom_max"] == 30
    assert not network.stores.loc["DE battery", "e_nom_extendable"]
    assert network.stores.loc["DE home battery", "e_nom"] == 0
    assert not network.stores.loc["DE home battery", "e_nom_extendable"]
    assert network.stores.loc["DE EV battery", "e_nom"] == 60
    assert network.stores.loc["DE EV battery", "e_nom_extendable"]
    assert network.links.loc["DE battery charger", "p_nom"] == 0
    assert not network.links.loc["DE battery charger", "p_nom_extendable"]
    assert network.links.loc["DE home battery discharger", "p_nom"] == 4
    assert network.links.loc["DE V2G", "p_nom"] == 15
    assert network.links.loc["DE V2G", "p_nom_extendable"]
    assert network.storage_units.loc["DE battery unit", "p_nom"] == 9

    exclude_technology(network, "electrolysis")
    assert network.links.loc["DE H2 Electrolysis", "p_nom"] == 20
    assert network.links.loc["DE H2 Electrolysis", "p_nom_max"] == 20
    assert not network.links.loc["DE H2 Electrolysis", "p_nom_extendable"]
    exclude_technology(network, "renovation")
    assert network.generators.loc["DE retrofitting", "p_nom"] == 0
    assert network.generators.loc["DE retrofitting", "p_nom_max"] == 0
    assert not network.generators.loc["DE retrofitting", "p_nom_extendable"]
    exclude_technology(network, "nuclear")
    assert network.generators.loc["DE nuclear", "p_nom"] == 100
    assert network.generators.loc["DE nuclear", "p_nom_max"] == 100
    assert not network.generators.loc["DE nuclear", "p_nom_extendable"]
    assert network.generators.loc["FR nuclear", "p_nom"] == 50


def test_nuclear_expansion_opens_and_the_exclusion_keeps_todays_fleet():
    network = pypsa.Network()
    network.add("Bus", "electricity")
    network.add("Generator", "FR nuclear", bus="electricity", carrier="nuclear", p_nom=50, p_nom_min=50, p_nom_extendable=False, p_nom_max=0)
    network.add("Generator", "DE solar", bus="electricity", carrier="solar", p_nom=10, p_nom_extendable=True, p_nom_max=100)

    assert allow_nuclear_expansion(network) == 1
    assert network.generators.loc["FR nuclear", "p_nom"] == 50
    assert network.generators.loc["FR nuclear", "p_nom_extendable"]
    assert math.isinf(network.generators.loc["FR nuclear", "p_nom_max"])
    assert network.generators.loc["DE solar", "p_nom_max"] == 100

    exclude_technology(network, "nuclear")
    assert network.generators.loc["FR nuclear", "p_nom"] == 50
    assert network.generators.loc["FR nuclear", "p_nom_min"] == 50
    assert network.generators.loc["FR nuclear", "p_nom_max"] == 50
    assert not network.generators.loc["FR nuclear", "p_nom_extendable"]


def test_unknown_technology_is_rejected():
    network = pypsa.Network()
    with pytest.raises(ValueError, match="Unknown technology"):
        exclude_technology(network, "dac")


def test_macc_config_does_not_set_a_carbon_price():
    config = load_yaml(ROOT / "macc" / "config" / "config.2025.yaml")
    assert configured_co2_price(config) is None
    assert configured_co2_price({"tmac": {"enable": True, "co2_price": None}}) is None
    assert configured_co2_price({"tmac": {"enable": True, "co2_price": 42}}) == 42


def test_year_config_keeps_the_default_budget_and_uses_that_years_costs():
    config = build_config(2030)
    assert "co2_budget" not in config
    assert "macc" not in config
    assert config["costs"]["year"] == 2030
    assert config["tmac"]["enable"] is True
    assert config["tmac"]["exclude"] is None
    assert "nuclear" in config["electricity"]["extendable_carriers"]["Generator"]
    assert config["planning_horizons"] == [2030]
    written = load_yaml(config_path(2030))
    assert written["run"]["prefix"] == "tmac"
    assert "co2_budget" not in written


def test_each_year_has_nine_runs_and_only_the_reference_keeps_the_budget():
    scenarios = build_scenarios(2025)
    assert list(scenarios) == scenario_names(2025)
    assert scenarios["2025-REF"] == {}
    assert scenarios["2025-PRICE"]["co2_budget"]["upper"] is None
    assert scenarios["2025-NO-SOLAR"]["tmac"]["exclude"] == "solar"
    assert scenarios["2025-NO-SOLAR"]["tmac"]["co2_price"] is None
    written = load_yaml(scenario_path(2025))
    assert len(written) == 9
    assert "co2_budget" not in written["2025-REF"]


def test_shadow_price_is_not_written_onto_the_reference():
    updated = with_shadow_price(build_scenarios(2040), 87.5)
    assert updated["2040-REF"] == {}
    assert updated["2040-PRICE"]["tmac"]["co2_price"] == 87.5
    assert updated["2040-NO-NUCLEAR"]["tmac"]["co2_price"] == 87.5
    assert updated["2040-NO-NUCLEAR"]["co2_budget"]["upper"] is None
    assert updated["2040-PRICE"]["tmac"]["exclude"] is None


def test_selector_repeats_the_run_block(tmp_path):
    path = _selector(tmp_path, 2025, "2025-REF")
    data = yaml.safe_load(path.read_text())
    assert data["run"]["name"] == ["2025-REF"]
    assert data["run"]["prefix"] == "tmac"
    assert data["run"]["scenarios"]["file"] == "tmac/scenarios/2025.yaml"


def test_shadow_price_is_the_negative_of_the_upper_bound_dual(tmp_path):
    import xarray as xr

    dataset = xr.Dataset(
        {"global_constraints_mu": ("global_constraints_i", [-3.0, -18.5])},
        coords={"global_constraints_i": ["CO2Limit-lower", "CO2Limit-upper"]},
    )
    path = tmp_path / "solved.nc"
    dataset.to_netcdf(path)
    assert read_shadow_price(path) == 18.5


def test_marginal_abatement_cost_signs():
    negative = marginal_abatement_cost(80, 10, 100, 30)
    assert negative == pytest.approx(-1.0)
    positive = marginal_abatement_cost(120, 10, 100, 30)
    assert positive == pytest.approx(1.0)
    assert math.isnan(marginal_abatement_cost(100, 10, 80, 10))


def test_mac_table_sorts_lowest_cost_first():
    frame = mac_table(
        {"cost": 100.0, "emissions": 10.0},
        [
            {"technology": "solar", "cost": 130.0, "emissions": 20.0},
            {"technology": "nuclear", "cost": 90.0, "emissions": 40.0},
        ],
    )
    assert list(frame["technology"]) == ["solar", "nuclear"]
    assert frame.loc[0, "mac_eur_per_t"] == pytest.approx((100 - 130) / (20 - 10))
    assert frame.loc[0, "label"] == "No solar"


def test_annual_emissions_follow_the_final_store_level():
    network = pypsa.Network()
    network.set_snapshots(pd.date_range("2025-01-01", periods=2, freq="h"))
    network.snapshot_weightings.loc[:, :] = 4380.0
    network.add("Bus", "co2 atmosphere", carrier="co2")
    network.add("Store", "co2 atmosphere", bus="co2 atmosphere", carrier="co2", e_nom=1e9)
    network.stores_t.e["co2 atmosphere"] = [10.0, 25.0]
    assert annual_co2_tonnes(network) == pytest.approx(25.0)


def test_figures_write_both_panels(tmp_path):
    frame = mac_table(
        {"cost": 100.0, "emissions": 5.0e6},
        [
            {"technology": "solar", "cost": 80.0, "emissions": 8.0e6},
            {"technology": "onwind", "cost": 140.0, "emissions": 6.0e6},
        ],
    )
    write_figures(frame, 2025, tmp_path)
    for name in ("figure_a_technology_mac_2025.png", "figure_b_cumulative_mac_2025.png"):
        path = tmp_path / name
        assert path.stat().st_size > 0


def _toy_network():
    network = pypsa.Network()
    network.set_snapshots(pd.date_range("2025-01-01", periods=3, freq="h"))
    network.snapshot_weightings.loc[:, :] = 1.0
    network.add("Carrier", "co2", co2_emissions=-1.0)
    network.add("Bus", "fuel")
    network.add("Bus", "elec")
    network.add("Bus", "co2 atmosphere", carrier="co2")
    network.add("Generator", "fuel market", bus="fuel", carrier="fuel", p_nom=100, marginal_cost=0)
    # Each link can deliver 1 MWh over the three hours. Clean covers the rest.
    network.add(
        "Link",
        "cheap",
        bus0="fuel",
        bus1="elec",
        bus2="co2 atmosphere",
        carrier="cheap",
        p_nom=1.0 / 3.0,
        efficiency=1.0,
        efficiency2=1.0,
        marginal_cost=10,
    )
    network.add(
        "Link",
        "mid",
        bus0="fuel",
        bus1="elec",
        bus2="co2 atmosphere",
        carrier="mid",
        p_nom=1.0 / 3.0,
        efficiency=1.0,
        efficiency2=1.0,
        marginal_cost=20,
    )
    network.add("Generator", "clean", bus="elec", carrier="clean", p_nom=5, marginal_cost=50)
    network.add(
        "Store",
        "co2 atmosphere",
        bus="co2 atmosphere",
        carrier="co2",
        e_nom=1e6,
        e_min_pu=-1,
        e_initial=0,
    )
    network.add("Load", "demand", bus="elec", carrier="load", p_set=1.0)
    return network


def _solve(network, price=None, cap=None):
    network.optimize.create_model(include_objective_constant=False)
    if cap is not None:
        level = network.model["Store-e"].loc[network.snapshots[-1], "co2 atmosphere"]
        network.model.add_constraints(level <= cap, name="CO2Limit-upper")
    if price is not None:
        add_co2_price(network, price, network.snapshots)
    network.optimize.solve_model(solver_name="highs")
    return network


def test_priced_dispatch_matches_the_constrained_dispatch():
    pytest.importorskip("highspy")
    capped = _solve(_toy_network(), cap=1.0)
    assert float(capped.links_t.p0["cheap"].sum()) == pytest.approx(1.0, abs=1e-4)
    assert float(capped.links_t.p0["mid"].sum()) == pytest.approx(0.0, abs=1e-4)
    assert float(capped.generators_t.p["clean"].sum()) == pytest.approx(2.0, abs=1e-4)
    # At this kink the shadow price can be any value between the two steps.
    price = -float(capped.model.constraints["CO2Limit-upper"].dual)
    assert price == pytest.approx(35.0, abs=5.0)

    priced = _solve(_toy_network(), price=35.0)
    assert float(priced.links_t.p0["cheap"].sum()) == pytest.approx(1.0, abs=1e-4)
    assert float(priced.links_t.p0["mid"].sum()) == pytest.approx(0.0, abs=1e-4)
    assert float(priced.generators_t.p["clean"].sum()) == pytest.approx(2.0, abs=1e-4)
    emissions = float(priced.stores_t.e["co2 atmosphere"].iloc[-1])
    assert emissions == pytest.approx(1.0, abs=1e-4)
    assert float(priced.objective) == pytest.approx(110.0 + 35.0 * emissions, abs=1e-2)

    cheap_power = _solve(_toy_network(), price=5.0)
    assert float(cheap_power.links_t.p0["cheap"].sum()) == pytest.approx(1.0, abs=1e-4)
    assert float(cheap_power.links_t.p0["mid"].sum()) == pytest.approx(1.0, abs=1e-4)

    dear_power = _solve(_toy_network(), price=60.0)
    assert float(dear_power.links_t.p0["cheap"].sum()) == pytest.approx(0.0, abs=1e-4)
    assert float(dear_power.links_t.p0["mid"].sum()) == pytest.approx(0.0, abs=1e-4)
