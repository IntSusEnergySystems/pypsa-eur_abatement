# Technology-specific abatement costs

This post-processing uses the solved TMAC priced run for each planning year.
It does not start a new optimisation and it does not change the TMAC results.

From the repository root:

```bash
pixi run tsmac
```

One year:

```bash
pixi run tsmac-year year=2035
```

The tables are written to `tsmac/results`. The figures are written to
`tsmac/results/figures`.

## What is compared

For a technology `i` in a priced year, `Q_i` is the annual useful energy that
technology produces. A new fossil plant is then costed to deliver that same
annual energy, running at a flat output for the 8,760 hours of the year. The
plant is not required to follow the technology's hourly profile, and it is
not given the technology's capacity.

```
AC_i = (C_i - C_fossil) / (E_fossil - E_i)
```

`C` is annualised capital, fixed operation, variable operation and fuel, in
EUR per year. The carbon price is left out of both costs because the tonnes
are in the denominator. A negative cost means the technology supplies the
service for less money than the new fossil plant.

| Technology | `Q_i` from the priced run | Fossil plant |
|---|---|---|
| Solar, rooftop and tracking | Electricity generated | New CCGT |
| Onshore wind | Electricity generated | New CCGT |
| Offshore wind, AC, DC and floating | Electricity generated | New CCGT |
| Nuclear | Electricity generated | New CCGT |
| Electrolysis | Hydrogen produced | New SMR |
| Renovation | Heat demand removed | New gas boiler |

`C_i` is taken from the priced network: `capital_cost * p_nom_opt` plus
`marginal_cost` times the annual dispatch. That is the annual cost the
scenario assigns to the fleet that produces `Q_i`, including existing plants
when the network still carries their capital cost.

A technology that produces less than 1 TWh is reported as zero. The ratio
from a few gigawatt hours is not an abatement cost. The output is still
stored in the table.

`C_fossil` and `E_fossil` use that year's processed technology costs
(`resources/tmac/{year}-PRICE/costs_{year}_processed.csv`):

- CCGT capital and marginal cost are per MWh of electricity. The marginal
  cost already contains the gas and the variable operation. Emissions are the
  gas CO2 intensity divided by the CCGT efficiency.
- SMR capital in the scenario is per MW of gas input, because that is the
  link capacity. Gas and variable operation are added from the gas price and
  the SMR efficiency. Emissions are the gas CO2 intensity of that gas.
- Saved heat on an urban-central bus uses the central gas boiler. Other saved
  heat uses the decentral gas boiler and the scenario's 1.1 overbuild. Fuel
  is the gas price divided by the boiler efficiency.

## Electrolysis

The electrolyser link cost does not contain the electricity it consumes. The
electricity is added once, valued at the marginal price of its electricity
bus in each priced hour. The hydrogen is the electricity input times the link
efficiency. Waste heat is not given a credit.

`E_i` is the electricity consumed times the priced system's fossil CO2 per
MWh of electricity. That intensity is the CO2 of the fossil power links
divided by all electricity produced. Direct emissions of the electrolyser are
zero.

## Batteries

Batteries are not given a gas-plant abatement cost. They move electricity in
time rather than produce it. `battery_system_{year}.csv` copies the TMAC
whole-system ratio for the battery exclusion:

```
(priced resource cost - exclusion resource cost) / (exclusion emissions - priced emissions)
```

## Figures

- `figure_abatement_{year}.png` shows `AC_i` for the six technologies. A
  negative bar is a cost below the fossil plant.
- `figure_abatement_horizons.png` shows those six costs for every solved year.
