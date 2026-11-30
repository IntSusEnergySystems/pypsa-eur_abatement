# Overnight marginal abatement cost scenarios

Six planning years, each solved as its own overnight run. A year cannot share
a workflow with another year, because PyPSA-Eur builds the network from one
`planning_horizons` list. There are 7 scenarios per year and 42 solves.

From the repository root:

```bash
pixi run macc-year year=2025
```

All six years, in order:

```bash
pixi run macc
```

Gurobi uses 8 threads. `MACC_CORES` must be at least 8. Run one year at a
time if a solve for that year is already going.

## How one planning year is solved

`macc/config/config.{year}.yaml` sets the planning year, technology-data
v0.16.0 costs and efficiencies from the 2025 cost file, weather year 2013, a 6 h time step, and one
node per country. The sector network is built once for that year and reused.
BAU then freezes the existing fleet and applies the EU reference demand.
The mitigation runs use that same demand, leave investment open, and add a
CO2 cap. Industry uses today's specific energy consumption and fuel mix in
every year (`sector_ratios_fraction_future` is 0). Shipping is oil only.

1. Solve `{year}-BAU`. No extra CO2 cap. Power capacity stays at the existing
   PyPSA fleet, further investment is switched off, and the country-sheet
   demand below is applied. Generation is not capped.
2. Read the BAU `co2 atmosphere` store and write the absolute caps into
   `macc/scenarios/{year}.yaml`.
3. Solve `{year}-MACC_2` through `{year}-MACC_6`. These use the same demand
   as BAU, may invest, and must stay under the cap.
4. After every scenario, refresh the study figures in `macc/postprocessing`.
   The EU reference and BAU are drawn as soon as that year's BAU exists, and
   each finished mitigation scenario adds a bar. A run costing more than
   five times BAU is left out.
5. Run `macc_postprocess` once the year's own PyPSA plots exist.

Snakemake skips files that already exist. `--rerun-incomplete` rebuilds a
scenario that stopped halfway. BAU and the mitigation runs serve the same
demand, so a MACC is the extra cost of new investment under a tighter cap.

## Scenarios

Each planning year is solved on its own. The six years are 2025, 2030, 2035,
2040, 2045 and 2050. Within a year, demand, weather, fuel prices and
technology costs stay fixed. The only change from one mitigation scenario to
the next is the CO2 cap. The reduction is from that year's own BAU emissions.

| Scenario | Reduction from this year's BAU | CO2 cap |
|---|---:|---|
| `{year}-BAU` | none | no additional CO2 constraint |
| `{year}-MACC_2` | 20% | 80% of BAU emissions |
| `{year}-MACC_3` | 40% | 60% of BAU emissions |
| `{year}-MACC_4` | 60% | 40% of BAU emissions |
| `{year}-MACC_5` | 80% | 20% of BAU emissions |
| `{year}-MACC_6` | 100% | zero, when the solve is feasible |

`MACC_6` is kept even though a zero cap may be infeasible. There is no 10%
step. The labels are not renumbered.

BAU and every mitigation run serve the EU Reference Scenario 2020 demand for
that year: industry, buildings, domestic transport, aviation bunkers and
maritime bunkers. Industry stays on today's fuel mix
(`sector_ratios_fraction_future` is 0) and shipping is oil only. Ammonia and
methanol demand are off. BAU cannot add capacity. Mitigation can.

## Equations

Emissions `E` are the final level of the `co2 atmosphere` store, divided by
the number of represented years. At the 6 hour resolution the snapshot
weights sum to one year, so the store level is already the annual tonnes.

The cap written after the BAU solve is a fraction of that year's BAU
emissions. `r` is the reduction in the table above.

```
E_{y,r} = E_{y,BAU} * (1 - r)
```

`C` is the annual system cost: annualised capital plus fixed and variable
operation, including fuel, taken from `statistics.capex` plus
`statistics.opex`. The solver objective is stored beside it and is left out
of the MAC, because it omits part of the capital of the existing fleet.
These runs have no CO2 price. BAU has no cap penalty.

Scenarios are ordered from BAU to the tightest cap. The marginal abatement
cost of step `i` is the extra system cost divided by the emissions removed
on that step, in EUR per tonne:

```
MAC_{y,i} = (C_{y,i} - C_{y,i-1}) / (E_{y,i-1} - E_{y,i})
```

The first step is BAU to `MACC_2`. A step that costs less than the previous
scenario has a negative MAC. If a step does not change emissions, the ratio
is left undefined.

The average cost of a scenario against BAU is

```
(C_{y,r} - C_{y,BAU}) / (E_{y,BAU} - E_{y,r})
```

`macc/compute_macc.py` writes both. `macc/common.py` holds the step formula.
`macc/extract_results.py` reads `C` and `E` from each solved network.

The CO2 shadow price drawn in Figure 3 is the negative of the dual of
`CO2Limit-upper`, in EUR per tonne. It is the cost of one more tonne inside
that scenario. The stepwise MAC is the cost of moving from one cap to the
next, so the two numbers answer different questions and are plotted together.

## BAU fleet

BAU capacities are the existing PyPSA fleet. Nuclear, solar, wind and hydro
already carry today's capacity. CCGT, OCGT, coal, lignite, oil and bioenergy
are taken from the power-plant inventory and kept by country. Lignite is
added to the coal link, because the sector model has no separate lignite
plant. Further investment in plants, storage, new carriers and the grid is
switched off. The mitigation solves use the same demand with investment left
open, plus the CO2 cap.

The EU reference workbook still supplies the demand totals and the comparison
bars. It does not replace the power-plant capacities. `python -m
macc.generate_scenarios` writes the workbook capacities to
`macc/data/ref2020_power_capacity.csv` for that comparison.

The same solve also reads the rest of each country sheet, except GHG, GDP and
imports. `python -m macc.generate_scenarios` writes the kept rows to
`macc/data/ref2020_country_balances.csv`.

BAU uses them as follows.

- Industry, residential plus tertiary, and domestic road transport are scaled
  to the sheet's final-energy totals. Residential and tertiary are one
  buildings group because the model stores useful heat, not fuel input.
  International aviation kerosene and international maritime fuel come from
  the bunker rows on each country's `_B` sheet. Their sum is the sheet's
  international-bunker energy. The domestic transport total excludes those
  bunkers, so they are applied on their own loads.
- Road electricity and oil are then split by the sheet's electricity share
  in road transport.
- Supply-side generation is limited by the existing fleet only. Annual
  electricity output is not capped. Unsustainable biomass, biogas and
  bioliquids stay available up to their potentials, but BAU does not force
  those potentials to be used. Coal and primary oil stay available at their
  fuel price: those generators are the fuel market, not power plants.
- Ammonia and methanol demand are turned off. Haber-Bosch and
  methanolisation stay at their current capacity. The mitigation runs use
  the same demand.
- Load shedding is enabled in every scenario. A bus can leave demand unmet at
  the default penalty of 100 000 EUR per unit, which is only used when no
  feasible supply remains.
- International maritime energy is written onto the `shipping oil` load in
  every year. Shipping has no methanol, hydrogen or LNG share.

Population, the renovation rate, the renewable-energy shares and passenger
and freight activity are stored in that table. They are already contained in
the final-energy totals and the generation mix, so they are not applied
again. The sheet's own GHG emissions are not used: BAU has no extra CO2 cap,
and the mitigation caps are taken from the solved BAU emissions.

The model keeps the EU members this PyPSA-Eur build can represent and that
have a country sheet: AT, BE, BG, CZ, DE, DK, EE, ES, FI, FR, GR, HR, HU,
IT, LT, LU, LV, NL, PL, PT, RO, SE, SI and SK. Greece is `EL` in the
workbook and `GR` in the model. Ireland is left out because, without Great
Britain, its land and sea area is disconnected from the modelled region.
Cyprus and Malta have sheets, but this model has no network data for them.
Countries without a sheet are not included.

## What is the same within a year

Weather year 2013, fuel prices, technology costs, efficiencies, administrative
clustering and the 6 h time step. Every planning year uses technology-data
v0.16.0 for 2025, so investment costs, fuel prices and efficiencies do not
change between 2025 and 2050. Demand follows the country sheets in every
scenario. The BAU fleet cannot grow, and its annual generation is not
capped. Mitigation runs may invest and add the CO2 cap.

## Figures

After each scenario finishes, `python -m macc.postprocessing` rewrites the
study figures in `macc/postprocessing/figures/`. A year appears once its BAU
is solved. The EU reference sheet is the first bar. Each finished mitigation
scenario adds a bar to that year's figure. A scenario whose annual cost is
more than five times that year's BAU is left out. The numbers are in
`macc/postprocessing/tables/scenario_comparison.csv`.

- Figure 1, `figure1_supply_{year}.png`: capacity, electricity generation and
  CO2. The reference bars are the EU sheet. Model CO2 is what the solved
  network adds to the atmosphere.
- Figure 2, `figure2_consumption_{year}.png`: final energy for industry,
  residential and tertiary, transport, international aviation and
  international maritime. Maritime includes every shipping fuel.
- Figure 9, `figure9_bau_reference_{year}.png`: the same capacity,
  electricity generation, CO2 and final energy as Figures 1 and 2, drawn
  only for the EU reference and BAU.
- Figure 3, `figure3_macc_shadow_{year}.png`: the marginal abatement cost of
  each mitigation strategy and the CO2 shadow price of `CO2Limit-upper`. The
  stored dual is negative; the plotted price is its opposite, in EUR/t.
- Figure 4, `figure4_technology_{year}.png`: installed capacity, electricity
  generation, fossil fuel use, electrolyser capacity, storage capacity,
  annual investment, and fuel plus operating cost, against the CO2 reduction
  from BAU.
- Figure 5, `figure5_macc_emissions_{year}.png`: change in annual investment
  of each technology relative to BAU. Extra investment is drawn above the
  axis and lower investment below it.
- Figure 6, `figure6_system_cost_{year}.png`: total annual system cost of
  BAU and each mitigation strategy.
- Figure 7, `figure7_technology_macc_{year}.png`: emissions and investment
  along the marginal abatement cost. The x-axis is the MACC of each step
  from one scenario to the next, `(C_i - C_{i-1}) / (E_{i-1} - E_i)`. The
  left axis is total CO2 emissions. The coloured bands are the technologies
  that deliver the reduction from that year's BAU, so the bottom of the
  bands is the scenario's emissions. The right axis is the change in annual
  investment compared with BAU. A planning year is drawn once its BAU and
  mitigation scenarios are solved.
- Figure 8, `figure8_operating_macc_{year}.png`: the same emissions chart.
  The right axis is the change in annual operating cost, fuel plus variable
  operation, compared with BAU. A lower operating bill is below zero.
