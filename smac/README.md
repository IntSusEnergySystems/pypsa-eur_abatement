# Shapley abatement costs

SMAC attributes the gap between the fully available priced system and the
system in which none of the sixteen technologies can add capacity. One study
holds the reference, the priced system, the sixteen single exclusions and the
combined removals. Shapley tables are written under `smac/` and
`results/smac/`. The carbon-price curve is a separate study in `cpac/`.

The sixteen technologies are solar, onshore wind, offshore wind, nuclear,
batteries, electrolysis, renovation, transmission, the hydrogen network
(new pipelines, retrofitted pipelines and hydrogen storage), the CO2 network,
heat pumps, DAC, BECCS, technology efficiency, industrial efficiency and
electric vehicles. Excluding one of the plants freezes new investment and
leaves the existing fleet. Excluding efficiency puts 2025 cost-file conversion
values on the components and keeps planning-year investment costs. Excluding
industrial efficiency scales industry demand back to today's sector ratios.
Excluding electric vehicles keeps the exogenous traffic from the config and
serves all of it with internal combustion engines; the chargers, vehicle-to-grid
links and EV batteries are closed. While
transmission is not excluded, each existing AC line and DC link may expand
by 50%. Excluding transmission freezes both at today's capacity.

## Coalitions

`C(S)` is the annual resource cost when the technologies in `S` are available:
capital plus operation, without the carbon payment. `E(S)` is annual
atmosphere CO2. Every coalition uses that year's reference shadow price
and has no CO2 cap.

The fully available system is the priced run. A coalition with one technology
frozen is the matching exclusion. A network already solved under
`results/tmac` is read and is not solved again. Coalitions that freeze two or
more technologies are solved here.
Sixteen removal orders are shared by 2030, 2040 and 2050. They form a Latin
square over GF(16): each technology is removed once at each step, from nothing
else removed yet through everything else already removed. Orders share
coalitions, and a shared set is solved once because cost and emissions depend
only on which technologies are frozen. The square has 172 coalitions plus the
reference, 173 solves per year, and 256 marginals. The orders are in
`permutations.yaml`.

## Abatement cost

Removing technology `i` from the available set `S` contributes:

```
delta_cost = C(S without i) - C(S)
delta_emissions = E(S without i) - E(S)
```

`phi_cost` and `phi_emissions_t` are the averages of those differences over the
sixteen orders. A positive cost contribution means the technology lowers resource
cost. A positive emissions contribution means it lowers emissions. The
abatement cost has the conventional sign:

```
AC = -phi_cost / phi_emissions_t
```

A negative cost means the technology cuts emissions and also lowers resource
cost. The ratio is left empty when the emissions contribution is zero. The
sixteen contributions still add up to the gap between the fully available and
fully restricted systems.

## How to run

Generate the scenario files, without solving:

```
pixi run python -m smac.generate
```

Solve the reference, the priced system, the exclusions and the combined removals:

```
pixi run smac
pixi run smac-year year=2030
```

Write the tables from networks that are already solved:

```
pixi run smac-report
```

`shapley_{year}.csv` has one row per technology. `marginals_{year}.csv` has
the ten contributions behind each average.

The method charts are written even before the combined removals are solved:

- `figure_reference_priced_{year}.png`: annual cost, CO2 emissions and served energy demand of the reference and the priced system, plus the reference shadow price and the carbon price charged in the priced system. Cost excludes the carbon payment.
- `figure_method.png`: one removal path, the definitions of ΔC and ΔE, the average, and the minus sign in the abatement cost.
- `figure_removal_orders.png`: the sixteen removal orders used in every planning year.

Once a year is complete, the result charts are:

- `figure_shapley_{year}.png`: the abatement cost, −φC / φE.
- `figure_macc_blocks_{year}.png`: the marginal abatement curve. Bar width is φ^E in Mt/year and the blocks run from the lowest cost to the highest. A technology that raises emissions on average is left off.
- `figure_contributions_{year}.png`: φC and φE before the ratio. A positive cost contribution is a lower resource cost. A positive emissions contribution is lower emissions.
- `figure_marginals_{year}.png`: the sixteen removal-order results for each technology and the average drawn through them.
- `figure_additivity_{year}.png`: the sixteen contributions stacked from the priced system to the fully restricted system.
- `figure_shapley_horizons.png` and `figure_contribution_horizons.png`: the same costs and contributions across the solved years.
