# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT

import pandas as pd
import pypsa
import pytest

from macc.existing_gas import apply_existing_gas, existing_gas_capacity


def _inventory(path):
    pd.DataFrame(
        [
            {"Fueltype": "Natural Gas", "Technology": "CCGT", "Country": "DE", "Capacity": 1000.0, "DateIn": 2010, "DateOut": pd.NA},
            {"Fueltype": "Natural Gas", "Technology": "Steam Turbine", "Country": "DE", "Capacity": 500.0, "DateIn": 2000, "DateOut": pd.NA},
            {"Fueltype": "Natural Gas", "Technology": "OCGT", "Country": "DE", "Capacity": 200.0, "DateIn": 2015, "DateOut": 2026},
            {"Fueltype": "Natural Gas", "Technology": "CCGT", "Country": "FR", "Capacity": 400.0, "DateIn": 2012, "DateOut": pd.NA},
            {"Fueltype": "Natural Gas", "Technology": "CCGT", "Country": "IT", "Capacity": 800.0, "DateIn": 2035, "DateOut": pd.NA},
            {"Fueltype": "Hard Coal", "Technology": "Steam Turbine", "Country": "DE", "Capacity": 9000.0, "DateIn": 1990, "DateOut": pd.NA},
        ]
    ).to_csv(path, index=False)


def _network():
    network = pypsa.Network()
    for code in ("DE", "FR"):
        network.add("Bus", f"{code}AC", carrier="AC", country=code)
        network.add("Bus", f"{code}AC gas", carrier="gas", country=code)
        network.add(
            "Link",
            f"{code}AC CCGT",
            bus0=f"{code}AC gas",
            bus1=f"{code}AC",
            carrier="CCGT",
            efficiency=0.5,
            p_nom=0,
            p_nom_extendable=True,
            p_nom_max=10,
        )
        network.add(
            "Link",
            f"{code}AC OCGT",
            bus0=f"{code}AC gas",
            bus1=f"{code}AC",
            carrier="OCGT",
            efficiency=0.4,
            p_nom=0,
            p_nom_extendable=True,
        )
    network.add(
        "Link",
        "DEAC coal",
        bus0="DEAC gas",
        bus1="DEAC",
        carrier="coal",
        efficiency=0.4,
        p_nom=0,
        p_nom_extendable=True,
    )
    return network


def test_existing_gas_keeps_each_country_and_retires_closed_plants(tmp_path):
    path = tmp_path / "powerplants.csv"
    _inventory(path)
    capacity = existing_gas_capacity(path, 2030, {"DE", "FR"})
    assert capacity.loc[("DE", "CCGT")] == 1500
    assert ("DE", "OCGT") not in capacity.index
    assert capacity.loc[("FR", "CCGT")] == 400
    assert ("IT", "CCGT") not in capacity.index

    network = _network()
    kept = apply_existing_gas(network, 2030, path)
    assert kept == 10900
    # Electric MW divided by efficiency is the fuel capacity of the link.
    assert network.links.loc["DEAC CCGT", "p_nom_min"] == 3000
    assert network.links.loc["DEAC CCGT", "p_nom"] == 3000
    assert network.links.loc["DEAC CCGT", "p_nom_max"] == 3000
    assert network.links.loc["DEAC CCGT", "p_nom_extendable"]
    assert network.links.loc["FRAC CCGT", "p_nom_min"] == 800
    assert network.links.loc["DEAC OCGT", "p_nom"] == 0
    assert network.links.loc["DEAC coal", "p_nom_min"] == 22500
    assert network.links.loc["DEAC coal", "p_nom_extendable"]


def test_bau_freeze_keeps_existing_capacity_and_blocks_investment():
    from macc.bau_capacities import apply_bau_capacities

    network = _network()
    network.generators.loc[:, "e_sum_min"] = 0.0
    apply_bau_capacities(network, 2030)
    assert network.links.loc["DEAC CCGT", "p_nom"] == 0
    assert not network.links.loc["DEAC CCGT", "p_nom_extendable"]
    assert network.links.loc["DEAC CCGT", "p_nom_max"] == 0


def test_missing_inventory_is_an_error(tmp_path):
    network = _network()
    with pytest.raises(FileNotFoundError):
        apply_existing_gas(network, 2030, tmp_path / "missing.csv")
