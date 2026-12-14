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


def test_removal_orders_are_a_latin_square():
    orders = removal_orders()
    assert len(orders) == PERMUTATION_COUNT == len(TECHNOLOGIES) == 16
    assert len(set(orders)) == 16
    assert {"dac", "beccs", "efficiency", "industry", "ev"}.issubset(TECHNOLOGIES)
    columns = [set() for _ in TECHNOLOGIES]
    coalitions_seen = {frozenset()}
    marginals = set()
    for order in orders:
        assert sorted(order) == sorted(TECHNOLOGIES)
        removed = set()
        for step, technology in enumerate(order):
            columns[step].add(technology)
            marginals.add((technology, frozenset(removed)))
            removed.add(technology)
            coalitions_seen.add(frozenset(removed))
    assert all(column == set(TECHNOLOGIES) for column in columns)
    assert len(coalitions_seen) == 172
    assert len(marginals) == 16 * 16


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
    assert len(singles) == len(TECHNOLOGIES)
    assert all(len(item) == 1 for item in singles)
    assert len(removals) + len(singles) + 1 == 172
    assert len(intermediates) <= PERMUTATION_COUNT * (len(TECHNOLOGIES) - 2)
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


def test_contributions_include_every_technology():
    costs = {}
    emissions = {}
    for order in removal_orders():
        removed = frozenset()
        costs[removed] = 0.0
        emissions[removed] = 0.0
        running = []
        for technology in order:
            running.append(technology)
            removed = frozenset(running)
            costs[removed] = float(len(removed))
            emissions[removed] = float(len(removed))
    frame = contributions(costs, emissions)
    assert list(frame["technology"]) == list(TECHNOLOGIES)
    assert set(frame["permutations"]) == {16}
    assert len(frame) == 16


def test_scenarios_cover_the_reference_and_the_coalitions():
    config = build_config(2030)
    assert "tmac" not in config
    assert config["run"]["prefix"] == "smac"
    assert config["solving"]["options"]["model_kwargs"]["solver_dir"] == "resources/smac/solver-tmp"
    assert config["solving"]["solver"]["options"] == "gurobi-numeric-focus"
    focus = config["solving"]["solver_options"]["gurobi-numeric-focus"]
    assert focus["NumericFocus"] == 3
    assert focus["BarConvTol"] == 1.0e-05
    assert focus["FeasibilityTol"] == 0.0001
    assert focus["OptimalityTol"] == 0.0001
    assert focus["threads"] == 8
    assert focus["Seed"] == 123
    scenarios = build_scenarios(2030, price=87.0)
    assert scenarios["2030-REF"] == {}
    assert scenarios["2030-PRICE"]["smac"]["exclude"] == []
    assert scenarios["2030-NO-SOLAR"]["smac"]["exclude"] == ["solar"]
    assert scenarios["2030-NO-DAC"]["smac"]["exclude"] == ["dac"]
    assert scenarios["2030-NO-BECCS"]["smac"]["exclude"] == ["beccs"]
    assert scenarios["2030-NO-EFFICIENCY"]["smac"]["exclude"] == ["efficiency"]
    assert scenarios["2030-NO-INDUSTRY"]["smac"]["exclude"] == ["industry"]
    assert scenarios["2030-NO-EV"]["smac"]["exclude"] == ["ev"]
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


def test_dac_and_beccs_freeze_only_their_own_links():
    import pypsa

    from smac.exclude import exclude_technology

    network = pypsa.Network()
    network.add("Bus", "electricity")
    network.add("Bus", "co2")
    network.add("Link", "dac", bus0="electricity", bus1="co2", carrier="DAC", p_nom=0, p_nom_min=0, p_nom_extendable=True, p_nom_max=20)
    network.add("Link", "biomass", bus0="electricity", bus1="co2", carrier="solid biomass for industry CC", p_nom=2, p_nom_min=2, p_nom_extendable=True, p_nom_max=40)
    network.add("Link", "gas", bus0="electricity", bus1="co2", carrier="gas for industry CC", p_nom=3, p_nom_min=3, p_nom_extendable=True, p_nom_max=30)
    assert exclude_technology(network, "dac") == 1
    assert not network.links.loc["dac", "p_nom_extendable"]
    assert network.links.loc["biomass", "p_nom_extendable"]
    assert exclude_technology(network, "beccs") == 1
    assert not network.links.loc["biomass", "p_nom_extendable"]
    assert network.links.loc["gas", "p_nom_extendable"]


def test_efficiency_uses_2025_conversion_and_keeps_the_planning_year_cost():
    import pypsa

    from smac.performance import apply_reference_efficiencies

    planning = pd.DataFrame(
        {
            "efficiency": {"electrolysis": 0.70, "decentral gas boiler": 0.99, "CCGT": 0.60},
            "VOM": {"electrolysis": 0.0, "decentral gas boiler": 0.0, "CCGT": 2.0},
        }
    )
    reference = pd.DataFrame(
        {
            "efficiency": {"electrolysis": 0.59, "decentral gas boiler": 0.975, "CCGT": 0.57},
            "VOM": {"electrolysis": 0.0, "decentral gas boiler": 0.0, "CCGT": 2.0},
        }
    )
    network = pypsa.Network()
    network.add("Bus", "electricity")
    network.add("Bus", "heat")
    network.add("Bus", "hydrogen")
    network.add("Link", "electrolysis", bus0="electricity", bus1="hydrogen", carrier="H2 Electrolysis", efficiency=0.70, capital_cost=100.0, p_nom_extendable=True)
    network.add("Link", "boiler", bus0="electricity", bus1="heat", carrier="rural gas boiler", efficiency=0.99, capital_cost=99.0, p_nom_extendable=True)
    network.add("Link", "pump", bus0="heat", bus1="electricity", carrier="urban central air-sourced heat pump", efficiency=0.30, capital_cost=50.0, p_nom_extendable=True)
    network.add("Generator", "new", bus="electricity", carrier="CCGT", p_nom_extendable=True, efficiency=0.60, marginal_cost=2.0 + 40.0 / 0.60)
    network.add("Generator", "old", bus="electricity", carrier="CCGT", p_nom_extendable=False, efficiency=0.40, marginal_cost=80.0)
    changed = apply_reference_efficiencies(network, 2050, planning, reference)
    assert changed == 3
    assert network.links.at["electrolysis", "efficiency"] == 0.59
    assert network.links.at["electrolysis", "capital_cost"] == 100.0
    assert network.links.at["boiler", "efficiency"] == 0.975
    assert math.isclose(network.links.at["boiler", "capital_cost"], 99.0 * 0.975 / 0.99)
    assert network.links.at["pump", "efficiency"] == 0.30
    assert network.generators.at["new", "efficiency"] == 0.57
    assert network.generators.at["new", "marginal_cost"] == 2.0 + 40.0 / 0.57
    assert network.generators.at["old", "efficiency"] == 0.40
    assert network.generators.at["old", "marginal_cost"] == 80.0


def test_efficiency_removal_uses_2025_values_on_every_conversion_port():
    import pypsa

    from smac.performance import apply_reference_efficiencies, read_cost_parameters

    planning = read_cost_parameters(2030)
    reference = read_cost_parameters(2025)
    network = pypsa.Network()
    network.add("Bus", "electricity")
    network.add("Bus", "gas")
    network.add("Bus", "heat")
    ccgt = float(planning.at["CCGT", "efficiency"])
    network.add(
        "Link",
        "ccgt",
        bus0="gas",
        bus1="electricity",
        carrier="CCGT",
        efficiency=ccgt,
        capital_cost=100.0 * ccgt,
        marginal_cost=3.0 * ccgt,
    )
    battery = float(planning.at["battery inverter", "efficiency"]) ** 0.5
    network.add(
        "Link",
        "battery",
        bus0="electricity",
        bus1="electricity",
        carrier="battery charger",
        efficiency=battery,
        capital_cost=50.0,
    )
    electrolysis = float(planning.at["electrolysis", "efficiency"])
    network.add(
        "Link",
        "electrolysis",
        bus0="electricity",
        bus1="electricity",
        carrier="H2 Electrolysis",
        efficiency=electrolysis,
        efficiency2=(0.84 - electrolysis) * 0.25,
        capital_cost=80.0,
    )
    biomass = float(planning.at["electrobiofuels", "efficiency-biomass"])
    hydrogen = float(planning.at["electrobiofuels", "efficiency-hydrogen"])
    network.add(
        "Link",
        "electrobiofuels",
        bus0="electricity",
        bus1="electricity",
        carrier="electrobiofuels",
        efficiency=biomass,
        efficiency2=-biomass / hydrogen,
    )
    network.add(
        "Link",
        "pump",
        bus0="heat",
        bus1="electricity",
        carrier="rural air heat pump",
        efficiency=1.0,
        efficiency2=0.4,
    )
    network.add("Generator", "solar", bus="electricity", carrier="solar", efficiency=1.0, p_max_pu=0.2)
    network.add("Generator", "onwind", bus="electricity", carrier="onwind", efficiency=1.0, p_max_pu=0.3)
    network.add("Generator", "offwind", bus="electricity", carrier="offwind-ac", efficiency=1.0, p_max_pu=0.5)
    apply_reference_efficiencies(network, 2030, planning, reference)

    def close(value, target):
        assert math.isclose(float(value), float(target), rel_tol=1e-6, abs_tol=1e-6)

    close(network.links.at["ccgt", "efficiency"], reference.at["CCGT", "efficiency"])
    close(network.links.at["ccgt", "capital_cost"], 100.0 * float(reference.at["CCGT", "efficiency"]))
    close(network.links.at["ccgt", "marginal_cost"], 3.0 * float(reference.at["CCGT", "efficiency"]))
    close(network.links.at["battery", "efficiency"], float(reference.at["battery inverter", "efficiency"]) ** 0.5)
    assert network.links.at["battery", "capital_cost"] == 50.0
    updated = float(reference.at["electrolysis", "efficiency"])
    close(network.links.at["electrolysis", "efficiency"], updated)
    close(network.links.at["electrolysis", "efficiency2"], (0.84 - updated) * 0.25)
    assert network.links.at["electrolysis", "capital_cost"] == 80.0
    revised_biomass = float(reference.at["electrobiofuels", "efficiency-biomass"])
    revised_hydrogen = float(reference.at["electrobiofuels", "efficiency-hydrogen"])
    close(network.links.at["electrobiofuels", "efficiency"], revised_biomass)
    close(network.links.at["electrobiofuels", "efficiency2"], -revised_biomass / revised_hydrogen)
    assert network.links.at["pump", "efficiency2"] == 0.4
    assert network.generators.at["solar", "efficiency"] == 1.0
    assert network.generators.at["onwind", "efficiency"] == 1.0
    assert network.generators.at["offwind", "efficiency"] == 1.0


def test_industry_removal_scales_demand_to_today():
    import pypsa

    from smac.performance import apply_industry_demands

    network = pypsa.Network()
    network.set_snapshots(pd.date_range("2030-01-01", periods=2, freq="h"))
    network.add("Bus", "electricity")
    network.add("Load", "DE industry electricity", bus="electricity", carrier="industry electricity", p_set=10.0)
    network.loads_t.p_set["DE industry electricity"] = [8.0, 12.0]
    horizon = pd.DataFrame({"electricity": [20.0]}, index=["DE"])
    today = pd.DataFrame({"electricity": [10.0]}, index=["DE"])
    assert apply_industry_demands(network, horizon, today) == 1
    assert network.loads.at["DE industry electricity", "p_set"] == 5.0
    assert list(network.loads_t.p_set["DE industry electricity"]) == [4.0, 6.0]


def test_removing_electric_vehicles_moves_their_share_onto_combustion(monkeypatch):
    import pypsa

    import smac.transport as transport
    from smac.exclude import exclude_technology

    monkeypatch.setattr(
        transport,
        "transport_shares",
        lambda year: {"ice": 0.8, "electric": 0.2, "fuel_cell": 0.0},
    )
    network = pypsa.Network()
    network.set_snapshots(pd.date_range("2013-01-01", periods=2, freq="6h"))
    network.add("Bus", "DE")
    network.add("Bus", "DE EV battery")
    network.add("Bus", "DE land transport oil", carrier="land transport oil")
    network.add("Load", "DE land transport EV", bus="DE EV battery", carrier="land transport EV", p_set=0.0)
    network.add("Load", "DE land transport oil", bus="DE land transport oil", carrier="land transport oil", p_set=0.0)
    network.loads_t.p_set["DE land transport EV"] = [10.0, 20.0]
    network.loads_t.p_set["DE land transport oil"] = [80.0, 40.0]
    network.add("Link", "DE BEV charger", bus0="DE", bus1="DE EV battery", carrier="BEV charger", p_nom=5.0, p_nom_extendable=False)
    network.add("Link", "DE V2G", bus0="DE EV battery", bus1="DE", carrier="V2G", p_nom=4.0, p_nom_extendable=False)
    network.add("Store", "DE EV battery", bus="DE EV battery", carrier="EV battery", e_nom=9.0, e_nom_extendable=False)
    network.add("Link", "pump", bus0="DE", bus1="DE", carrier="rural air heat pump", p_nom=3.0, p_nom_extendable=True)
    exclude_technology(network, "ev", planning_year=2030)
    assert list(network.loads_t.p_set["DE land transport oil"]) == [100.0, 50.0]
    assert list(network.loads_t.p_set["DE land transport EV"]) == [0.0, 0.0]
    assert network.links.at["DE BEV charger", "p_nom"] == 0.0
    assert network.links.at["DE V2G", "p_nom"] == 0.0
    assert bool(network.links.at["DE BEV charger", "p_nom_extendable"]) is False
    assert network.stores.at["DE EV battery", "e_nom"] == 0.0
    assert network.links.at["pump", "p_nom"] == 3.0


def test_removing_electric_vehicles_builds_combustion_demand_when_the_share_is_zero(monkeypatch):
    import pypsa

    import smac.transport as transport
    from smac.exclude import exclude_technology

    monkeypatch.setattr(
        transport,
        "transport_shares",
        lambda year: {"ice": 0.0, "electric": 1.0, "fuel_cell": 0.0},
    )
    index = pd.date_range("2013-01-01", periods=2, freq="h")
    distance = pd.DataFrame({"DE": [16.0712, 32.1424]}, index=index)
    temperature = pd.DataFrame({"DE": [17.0, 17.0]}, index=index)
    monkeypatch.setattr(transport, "_transport_inputs", lambda nodes: (distance[nodes], temperature[nodes]))
    network = pypsa.Network()
    network.set_snapshots(index)
    network.add("Bus", "DE")
    network.add("Bus", "DE EV battery")
    network.add("Bus", "EU oil", carrier="oil")
    network.add("Bus", "co2 atmosphere")
    network.add("Load", "DE land transport EV", bus="DE EV battery", carrier="land transport EV", p_set=0.0)
    network.loads_t.p_set["DE land transport EV"] = [5.0, 5.0]
    network.add(
        "Link",
        "DE agriculture machinery oil",
        bus0="EU oil",
        bus1="DE",
        bus2="co2 atmosphere",
        carrier="agriculture machinery oil",
        efficiency2=0.2571,
        p_nom_extendable=True,
    )
    network.add("Link", "DE BEV charger", bus0="DE", bus1="DE EV battery", carrier="BEV charger", p_nom=5.0)
    exclude_technology(network, "ev", planning_year=2050)
    assert "DE land transport oil" in network.loads.index
    assert list(network.loads_t.p_set["DE land transport oil"]) == [1.0, 2.0]
    assert list(network.loads_t.p_set["DE land transport EV"]) == [0.0, 0.0]
    assert network.links.at["DE land transport oil", "bus0"] == "EU oil"
    assert network.links.at["DE land transport oil", "efficiency2"] == 0.2571
    assert network.links.at["DE BEV charger", "p_nom"] == 0.0


def test_carbon_price_readers_stay_on_the_enabled_study():
    assert configured_co2_price({"smac": {"enable": True, "co2_price": 7}}) == 7
    assert configured_co2_price({"cpac": {"enable": True, "co2_price": -50}}) == -50
    assert configured_co2_price({}) is None
    assert pd.isna(abatement_cost(float("nan"), 2.0))
