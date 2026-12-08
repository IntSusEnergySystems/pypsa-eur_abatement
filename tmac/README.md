# Technology marginal abatement costs

Three planning years, 2030, 2040 and 2050. A year has thirteen solves: one
CO2-constrained reference, one priced reference, and eleven runs that block
new investment in a single technology. `pixi run study` solves these runs
and the Shapley coalitions for the same three years.

From the repository root, one year:

```bash
pixi run study-year year=2030
```

All three years, in order:

```bash
pixi run study
```

Gurobi uses 8 threads. The reference is solved first. Its CO2 shadow price
is written into the other twelve scenarios, and those are solved afterwards.

## What stays fixed inside a year

`tmac/config/config.{year}.yaml` sets the planning year, weather year 2013,
a 6 hour time step, and one node per country. The 28 countries are the EU
without Cyprus and Malta, plus the United Kingdom, Norway and Switzerland:
AT, BE, BG, CH, CZ, DE, DK, EE, ES, FI, FR, GB, GR, HR, HU, IE, IT, LT, LU,
LV, NL, NO, PL, PT, RO, SE, SI and SK.

Every run except `NO-TRANSMISSION` allows each existing AC line and DC link
to expand to 1.5 times its current capacity. `NO-TRANSMISSION` freezes both
at today's capacity. A corridor with no capacity today stays closed in either
case. The priced run and the eleven exclusions are the coalitions reused by
the Shapley sample, so they share this grid rule.

Technology costs, fuel prices and efficiencies come from that planning year's
own technology-data v0.16.0 file. Demand follows the default PyPSA-Eur
pathway for the year. The thirteen runs share one sector network. A technology
is closed, or the CO2 price is added, when that scenario is solved.

Today's thermal plants are kept as a lower bound in every run: CCGT, OCGT,
hard coal, lignite on the coal link, oil, and bioenergy on the biomass CHP
link. New capacity above that fleet is allowed, except in the run that
blocks that technology.

## Scenarios

| Scenario | What it solves |
|---|---|
| `{year}-REF` | All technologies available. The default PyPSA CO2 budget is a cap. |
| `{year}-PRICE` | Same system. The cap is removed and the reference shadow price is charged. |
| `{year}-NO-SOLAR` | Priced system, no new solar, rooftop solar or horizontal tracking. |
| `{year}-NO-ONWIND` | Priced system, no new onshore wind. |
| `{year}-NO-OFFWIND` | Priced system, no new AC, DC or floating offshore wind. |
| `{year}-NO-NUCLEAR` | Priced system, no new nuclear. |
| `{year}-NO-BATTERIES` | Priced system, no new utility or home batteries. |
| `{year}-NO-ELECTROLYSIS` | Priced system, no new electrolysis. |
| `{year}-NO-RENOVATION` | Priced system, no new building renovation. |

The reference cap is the default PyPSA budget, a fraction of 1990 CO2:

| Year | Fraction of 1990 |
|---|---:|
| 2025 | 0.648 |
| 2030 | 0.45 |
| 2035 | 0.25 |
| 2040 | 0.10 |
| 2045 | 0.05 |
| 2050 | 0 |

Electric-vehicle batteries and vehicle-to-grid stay available in the battery
exclusion. Solar thermal is not part of the solar exclusion. An exclusion
keeps capacity that is already built and sets the upper bound equal to that
capacity. Where the technology starts from zero, such as rooftop solar,
electrolysis and renovation, the whole option is closed.

Nuclear can be expanded in the reference, the priced run and every exclusion
except `NO-NUCLEAR`. The existing plants stay as the minimum. New nuclear can
be built only in countries that already have a nuclear generator.

## Equations

Emissions `E` are the final level of the `co2 atmosphere` store, divided by
the number of represented years. At the 6 hour resolution that level is the
annual tonnes. The reference constraint `CO2Limit-upper` limits this same
variable.

The carbon price is the shadow price of that constraint. The stored dual is
negative, so the price of one more tonne is

```
p_y = - mu(CO2Limit-upper)
```

in EUR per tonne. `{year}-PRICE` and the eleven exclusions drop the
constraint and add `p_y * E` to the solver objective. The price is applied
once, to the atmosphere store, so every tonne that reaches the atmosphere is
charged. It is not written into the store's marginal cost, and it does not
enter the operating-cost statistics.

Resource cost `C` is annualised capital plus operation, `statistics.capex`
plus `statistics.opex`. The carbon payment is in the solver objective and is
excluded from `C`.

The technology cost uses the priced reference as the full system and the
matching exclusion as the system without new investment in technology `i`:

```
ΔE_i = E_{without i} - E_{full}
ΔC_i = C_{full} - C_{without i}
MAC_i = ΔC_i / ΔE_i
```

`ΔE_i` is the annual tonnes removed by being allowed to invest in `i`.
`ΔC_i` is the resource cost saved by that investment. The ratio is EUR per
tonne.

A negative MAC means the technology cuts emissions and also lowers resource
cost. If removing it does not change emissions, the ratio is left undefined.
If removing it lowers emissions, `ΔE_i` is negative: the technology was not
an abatement option at that price, and the ratio is not an abatement cost.

These runs are solved at one carbon price. The MAC is the cost of losing new
investment in one technology while the rest of the system can still adjust.
Each ratio stands on its own.

`tmac/price.py` reads the shadow price and adds it to the objective.
`tmac/metrics.py` computes `C`, `E` and `MAC_i`. The table is
`tmac/results/technology_mac_{year}.csv`, sorted from the lowest MAC to the
highest.

## Figures

Both figures use that table. Bars are ordered from the lowest MAC to the
highest. A negative cost is drawn below the axis.

- Figure A, `figure_a_technology_mac_{year}.png`: each bar starts at zero.
  Its width is that technology's own `ΔE` in Mt/year. Its height is `MAC`.
  The bars overlap.
- Figure B, `figure_b_cumulative_mac_{year}.png`: the same bars placed end
  to end. The horizontal axis is the cumulative emissions reduction. A
  negative `ΔE` extends to the left.

A technology that moves only a few megatonnes can produce a very large ratio
even when the cost difference is modest. The table's `delta_cost` and
`delta_emissions_t` columns are the two numbers behind the ratio.

The same post-processing pass writes the study charts, with the priced
system as the baseline and one bar for each exclusion:

- `figure1_supply_{year}.png`: capacity, generation and CO2 for the reference, the priced system and each exclusion.
- `figure2_consumption_{year}.png`: final energy by sector.
- `figure3_tmac_shadow_{year}.png`: technology abatement cost and the year's CO2 price.
- `figure4_technology_{year}.png`: capacity, generation, fuel, storage and cost by scenario.
- `figure5_investment_{year}.png`: investment change against the priced system.
- `figure6_system_cost_{year}.png`: annual resource cost of each run.
- `figure7_technology_macc_{year}.png`: emissions and the investment change against the abatement cost.
- `figure7_priced_horizons.png`: emissions for 2030, 2040 and 2050. The baseline is the single 2025 historic run, which keeps today's capacity and has no CO2 limit. That year is not drawn. A later year is placed at `(C_year - C_2025) / (E_2025 - E_year)`. The coloured bands are the technologies that deliver the reduction from 2025. The right axis is that year's annual investment minus the 2025 investment.
- `figure7_priced_shadow.png`: the same emissions, bands and added investment. The horizontal axis is the CO2 shadow price of that year's reference, in EUR/t. 2025 is drawn at zero.
- `figure8_priced_horizons.png`: the same emissions line as the abatement-cost chart. The coloured bands are the change in fuel and variable operating cost against the 2025 historic run, for oil, gas, biomass, coal and nuclear. They are not the investment of solar, wind or the other supply technologies. A negative band is a decrease. The blue line is the total of those changes.
- `figure8_priced_shadow.png`: the same operating-cost decrease against the CO2 shadow price. Solve the baseline with `pixi run tmac-historic`. The four horizon charts are written at the end of that run, and again when the 2050 priced run finishes.
- `figure8_operating_macc_{year}.png`: emissions and the operating-cost change.
- `figure9_priced_reference_{year}.png`: the constrained reference and the priced system only.

They are written when a year's exclusions finish, into `tmac/results/figures`.
