# Carbon-price abatement curve

CPAC solves one fully available system at a ladder of carbon prices. It does
not freeze technologies and it does not use the SMAC scenarios. SMAC keeps
the reference, the priced system, the eleven exclusions and the Shapley
coalitions.

The prices, in EUR/t, are −50, −25, 0, 25, 50, 75, 100, 150, 200, 300, 400,
500 and 700. A negative price pays the system to emit, so the −50 run is the
high baseline. The step from there toward zero is the abatement that costs
less than nothing. Emissions reach zero, and can go below it, only at the
high end of the ladder. Direct air capture and biomass with carbon capture
are what cross zero, up to that year's sequestration limit.

## How to run

Write the scenario files, without solving:

```bash
pixi run python -m cpac.generate
```

Solve one year, or all three:

```bash
pixi run cpac-year year=2030
pixi run cpac
```

Draw the curve from networks that are already solved:

```bash
pixi run cpac-report
```

## Figures

`figure_price_curve_{year}.png` is the stacked emissions curve. The top of
the coloured area is the emissions of the lowest price. Each band is the
reduction from that baseline, and the bands sum to the fall in the atmosphere
store. The lower edge is that store, so it crosses zero when removal exceeds
emissions. Oil and gas boilers are not drawn as abatement: the CO2 they
stop emitting is shared by heat pumps and electric boilers in proportion to
the extra heat each delivers in that solve. SMR is credited to electrolysis.
BECCS is the CO2 removed by biomass with carbon capture.
Transmission and batteries have no direct emissions; their effect is inside
the electricity bands. The technology colours are the same ones used in the
SMAC charts.

`figure_capacity_{year}.png` is installed power against the carbon price.
`figure_costs_{year}.png` splits capital and operating cost, then shows those
two beside the carbon payment. The payment is outside the resource cost.
`figure_supply_{year}.png` is electricity generation and heat delivered, so
the boilers falling and the heat pumps rising are visible as energy, not only
as capacity.
