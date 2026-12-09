# Shapley abatement costs

SMAC attributes the gap between the fully available priced system and the
system in which none of the eleven technologies can add capacity. One study
holds the reference, the priced system, the eleven single exclusions and the
combined removals. Shapley tables are written under `smac/` and
`results/smac/`. The carbon-price curve is a separate study in `cpac/`.

The eleven technologies are solar, onshore wind, offshore wind, nuclear,
batteries, electrolysis, renovation, transmission, the hydrogen network
(new pipelines, retrofitted pipelines and hydrogen storage), the CO2 network
and heat pumps. Excluding one freezes new investment and leaves the existing
fleet. While transmission is not excluded, each existing AC line and DC link
may expand by 50%. Excluding transmission freezes both at today's capacity.

## Coalitions

`C(S)` is the annual resource cost when the technologies in `S` are available:
capital plus operation, without the carbon payment. `E(S)` is annual
atmosphere CO2. Every coalition uses that year's reference shadow price
and has no CO2 cap.

The fully available system is the priced run. A coalition with one technology
frozen is the matching exclusion. A network already solved under
`results/tmac` is read and is not solved again. Coalitions that freeze two or
more technologies are solved here.
Ten removal orders, seed `20260301`, are shared by 2030, 2040 and 2050. Each
order has eleven steps. The fully available system, the eleven single
exclusions and the all-off endpoint are solved once and reused. That leaves
at most nine new coalitions per order. This seed shares a few prefixes, so
each year has 85 intermediate coalitions plus the one all-off system: 86
solves, and 258 across the three years. The orders are in `permutations.yaml`.

## Abatement cost

Removing technology `i` from the available set `S` contributes:

```
delta_cost = C(S without i) - C(S)
delta_emissions = E(S without i) - E(S)
```

`phi_cost` and `phi_emissions_t` are the averages of those differences over the
ten orders. A positive cost contribution means the technology lowers resource
cost. A positive emissions contribution means it lowers emissions. The
abatement cost has the conventional sign:

```
AC = -phi_cost / phi_emissions_t
```

A negative cost means the technology cuts emissions and also lowers resource
cost. The ratio is left empty when the emissions contribution is zero. The
eleven contributions still add up to the gap between the fully available and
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
- `figure_removal_orders.png`: the ten removal orders used in every planning year.

Once a year is complete, the result charts are:

- `figure_shapley_{year}.png`: the abatement cost, −φC / φE.
- `figure_macc_blocks_{year}.png`: the marginal abatement curve. Bar width is φ^E in Mt/year and the blocks run from the lowest cost to the highest. A technology that raises emissions on average is left off.
- `figure_contributions_{year}.png`: φC and φE before the ratio. A positive cost contribution is a lower resource cost. A positive emissions contribution is lower emissions.
- `figure_marginals_{year}.png`: the ten removal-order results for each technology and the average drawn through them.
- `figure_additivity_{year}.png`: the eleven contributions stacked from the priced system to the fully restricted system.
- `figure_shapley_horizons.png` and `figure_contribution_horizons.png`: the same costs and contributions across the solved years.
