# Abatement cost definitions

All three numbers are EUR per tonne of CO2. They use the same sign:
a negative cost means the technology avoids a tonne at a resource cost
below the alternative it is compared with.

C is annualised investment plus operating cost. The carbon payment is
in the solver objective and is not part of C. E is the final
`co2 atmosphere` store divided by the number of represented years.

## TMAC

One technology is removed from the priced system of the same year.
Every other technology can still be built. The existing fleet stays.

```
ΔE = E(without i) − E(priced)
ΔC = C(priced) − C(without i)
MAC = ΔC / ΔE
```

The column is `mac_eur_per_t` in `tmac/results/technology_mac_{year}.csv`.
The ratio is left empty when removing the technology does not change emissions.

## Shapley

Ten removal orders, seed 20260301, are shared by 2030, 2040 and 2050.
At the step that removes technology i, S is the set still available
just before that step.

```
ΔC = C(S without i) − C(S)
ΔE = E(S without i) − E(S)
φ^C = mean of ΔC over the ten orders
φ^E = mean of ΔE over the ten orders
AC = −φ^C / φ^E
```

A positive φ^C means the technology lowers resource cost. A positive
φ^E means it lowers emissions. The minus sign puts the ratio on the
same side of zero as the TMAC cost. The column is `abatement_eur_per_t`
in `smac/results/shapley_{year}.csv`.

## TSMAC

This is the engineering cost of the service delivered in the priced
run, against one benchmark that supplies the same annual quantity and
runs flat through the year. The carbon price is not added to either cost.

```
AC = (C_technology − C_benchmark) / (E_benchmark − E_technology)
```

If the service is below 1,000,000 MWh, the plotted cost is 0. The CO2
network uses the same numeric cutoff in tonnes, so a flow below 1 Mt
is also shown as 0. The column is `abatement_eur_per_t` in
`tsmac/results/technology_abatement_{year}.csv`.

Benchmarks:

- Solar: CCGT
- Onshore wind: CCGT
- Offshore wind: CCGT
- Nuclear: CCGT
- Batteries: OCGT
- Electrolysis: SMR
- Renovation: gas boiler
- Transmission: CCGT
- Hydrogen network: SMR
- CO2 network: venting
- Heat pumps: gas boiler

Solar, onshore wind, offshore wind, nuclear and transmission are
priced against a new CCGT. Transmission counts the electricity moved
on AC lines and DC links, and a border crossing is counted on each
border. Batteries are priced against a new OCGT. Charging electricity
is valued at the bus marginal price, and its emissions use the priced
system's fossil electricity intensity. Electric-vehicle batteries are
left out. Electrolysis is priced against a new SMR. Its electricity is
valued at the bus marginal price. The hydrogen network is priced
against a new SMR that produces the hydrogen the pipelines move.
The electrolyser is left out of that cost, and hydrogen that crosses
several pipelines is counted on each one. Renovation and heat pumps
are priced against a new gas boiler of the same heat system. A central
boiler uses an overbuild of 1.0. Any other boiler uses the decentral
cost and an overbuild of 1.1. Heat-pump electricity is valued at the
bus marginal price. The CO2 network is priced against venting: the
alternative emits the tonnes the pipelines move and has no resource
cost. The network cost is the pipeline capital. Capture plants are
left out.

## Notes stored with the TSMAC rows

- 2030 Batteries: Utility and home batteries are compared with a new OCGT that generates the electricity they discharge. Charging electricity is valued at the bus marginal price. Electric-vehicle batteries are not included.
- 2030 CO2 network: Shown as zero because the priced run produces less than 1 TWh. The CO2 network is compared with venting the CO2 the pipelines move. Only the pipeline cost is included, not the capture plants. Output is tonnes of CO2.
- 2030 Electrolysis: Shown as zero because the priced run produces less than 1 TWh. Electricity is valued at the priced bus marginal price and is not in the link cost. Its emissions are the priced system's fossil electricity intensity.
- 2030 Heat pumps: Heat pumps are compared with a new gas boiler supplying the same heat. Central pumps use the central boiler. Other pumps use the decentral boiler and its 1.1 overbuild. Electricity is valued at the bus marginal price.
- 2030 Hydrogen network: Pipelines, retrofitted pipelines and hydrogen stores are compared with a new SMR that produces the hydrogen the pipelines move. Hydrogen crossing several pipelines is counted on each one. The electrolyser that makes the hydrogen is not included.
- 2030 Nuclear: Direct emissions are zero. The gas plant delivers the same annual electricity and runs flat for the year.
- 2030 Offshore wind: Direct emissions are zero. The gas plant delivers the same annual electricity and runs flat for the year.
- 2030 Onshore wind: Direct emissions are zero. The gas plant delivers the same annual electricity and runs flat for the year.
- 2030 Renovation: Heat saved by retrofitting is supplied by a new gas boiler of the same heat system. Central boilers use the central cost; other saved heat uses the decentral boiler and its 1.1 overbuild.
- 2030 Solar: Direct emissions are zero. The gas plant delivers the same annual electricity and runs flat for the year.
- 2030 Transmission: AC lines and DC links are compared with a new CCGT generating the electricity they move. Electricity that crosses several borders is counted on each border.
- 2040 Batteries: Utility and home batteries are compared with a new OCGT that generates the electricity they discharge. Charging electricity is valued at the bus marginal price. Electric-vehicle batteries are not included.
- 2040 CO2 network: The CO2 network is compared with venting the CO2 the pipelines move. Only the pipeline cost is included, not the capture plants. Output is tonnes of CO2.
- 2040 Electrolysis: Electricity is valued at the priced bus marginal price and is not in the link cost. Its emissions are the priced system's fossil electricity intensity.
- 2040 Heat pumps: Heat pumps are compared with a new gas boiler supplying the same heat. Central pumps use the central boiler. Other pumps use the decentral boiler and its 1.1 overbuild. Electricity is valued at the bus marginal price.
- 2040 Hydrogen network: Pipelines, retrofitted pipelines and hydrogen stores are compared with a new SMR that produces the hydrogen the pipelines move. Hydrogen crossing several pipelines is counted on each one. The electrolyser that makes the hydrogen is not included.
- 2040 Nuclear: Direct emissions are zero. The gas plant delivers the same annual electricity and runs flat for the year.
- 2040 Offshore wind: Direct emissions are zero. The gas plant delivers the same annual electricity and runs flat for the year.
- 2040 Onshore wind: Direct emissions are zero. The gas plant delivers the same annual electricity and runs flat for the year.
- 2040 Renovation: Heat saved by retrofitting is supplied by a new gas boiler of the same heat system. Central boilers use the central cost; other saved heat uses the decentral boiler and its 1.1 overbuild.
- 2040 Solar: Direct emissions are zero. The gas plant delivers the same annual electricity and runs flat for the year.
- 2040 Transmission: AC lines and DC links are compared with a new CCGT generating the electricity they move. Electricity that crosses several borders is counted on each border.
- 2050 Batteries: Utility and home batteries are compared with a new OCGT that generates the electricity they discharge. Charging electricity is valued at the bus marginal price. Electric-vehicle batteries are not included.
- 2050 CO2 network: The CO2 network is compared with venting the CO2 the pipelines move. Only the pipeline cost is included, not the capture plants. Output is tonnes of CO2.
- 2050 Electrolysis: Electricity is valued at the priced bus marginal price and is not in the link cost. Its emissions are the priced system's fossil electricity intensity.
- 2050 Heat pumps: Heat pumps are compared with a new gas boiler supplying the same heat. Central pumps use the central boiler. Other pumps use the decentral boiler and its 1.1 overbuild. Electricity is valued at the bus marginal price.
- 2050 Hydrogen network: Pipelines, retrofitted pipelines and hydrogen stores are compared with a new SMR that produces the hydrogen the pipelines move. Hydrogen crossing several pipelines is counted on each one. The electrolyser that makes the hydrogen is not included.
- 2050 Nuclear: Direct emissions are zero. The gas plant delivers the same annual electricity and runs flat for the year.
- 2050 Offshore wind: Direct emissions are zero. The gas plant delivers the same annual electricity and runs flat for the year.
- 2050 Onshore wind: Direct emissions are zero. The gas plant delivers the same annual electricity and runs flat for the year.
- 2050 Renovation: Heat saved by retrofitting is supplied by a new gas boiler of the same heat system. Central boilers use the central cost; other saved heat uses the decentral boiler and its 1.1 overbuild.
- 2050 Solar: Direct emissions are zero. The gas plant delivers the same annual electricity and runs flat for the year.
- 2050 Transmission: AC lines and DC links are compared with a new CCGT generating the electricity they move. Electricity that crosses several borders is counted on each border.
