# Technology-specific abatement costs

This post-processing uses the solved TMAC priced run for each planning year.
It does not start a new optimisation and it does not change the TMAC results.

From the repository root:

```bash
pixi run tsmac
```

One year:

```bash
pixi run tsmac-year year=2030
```

The planning years are 2030, 2040 and 2050. Technology colours are the same
ones used by the TMAC and SMAC charts.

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

| Technology | `Q_i` from the priced run | Benchmark |
|---|---|---|
| Solar, rooftop and tracking | Electricity generated | New CCGT |
| Onshore wind | Electricity generated | New CCGT |
| Offshore wind, AC, DC and floating | Electricity generated | New CCGT |
| Nuclear | Electricity generated | New CCGT |
| Batteries, utility and home | Electricity discharged | New OCGT |
| Electrolysis | Hydrogen produced | New SMR |
| Renovation | Heat demand removed | New gas boiler |
| Transmission, AC lines and DC links | Electricity moved | New CCGT |
| Hydrogen pipelines, retrofitted pipelines and stores | Hydrogen moved on the pipelines | New SMR |
| CO2 pipelines | CO2 moved, in tonnes | Venting that CO2 |
| Heat pumps | Heat delivered | New gas boiler |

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

## Batteries, networks and heat

Batteries are compared with a new OCGT. Charging electricity is priced at the
bus marginal price, and its emissions use the priced system's fossil
electricity intensity. Electric-vehicle batteries are not included.
`battery_system_{year}.csv` still keeps the separate TMAC whole-system ratio.

Transmission is compared with a new CCGT generating the electricity the lines
and DC links move. Electricity that crosses several borders is counted on
each border. The hydrogen network is compared with a new SMR producing the
hydrogen the pipelines move. The electrolyser is not included in that cost.
The CO2 network is compared with venting the CO2 the pipelines move. Only the
pipeline cost is included. Heat pumps are compared with a gas boiler of the
same heat system, and their electricity is priced like electrolysis.

## Figures

- `figure_abatement_{year}.png` shows `AC_i` for all eleven technologies. The
  bars are labelled by technology. The note under the chart names the
  benchmark used for each one. A negative bar is a cost below that benchmark.
- `figure_abatement_horizons.png` shows those eleven costs for every solved
  year, with the same benchmark note.
