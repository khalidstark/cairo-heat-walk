# Business model and honest challenge

Cost and price figures below are **planning assumptions to be validated with procurement quotes**, not measured facts; they are marked (A). Evidence claims marked (L) are from the general literature recalled by the team and must be re-checked before external use.

## Who pays
| Payer | What they get | Why they pay |
|---|---|---|
| Governorates (Cairo, Giza, new-city authorities), Ministry of Housing / NUCA | district ranking, hub and tree siting list, before/after monitoring from free Landsat | targeted tree and shade programmes, climate adaptation funding (green climate finance requires baselines) |
| Transit operators, microbus formalisation programmes, metro operator | shade at stops, heat-aware walk-time in catchments, hub priority | ridership and comfort; a few minutes of shade lowers perceived access cost (L) |
| Micromobility operators | e-bike hub value where 1.5-3 km walks are hot | demand uplift in hot hours (A, test with pilot data) |
| Real estate / developers / compounds | cool-walkability score per block | pricing and ESG reporting (A) |
| Rooftop PV developers | cell-temperature derating by area via `pv_cell_temperature` | yield accuracy (small: Faiman cell T mostly follows air T and irradiance, LST is not ambient) |

Revenue model: a B2G subscription or one-off analytic contract per governorate (A: low five figures USD for a city-wide siting study), plus API access for operators. Marginal data cost is near zero (free Landsat, WorldCover, OSM, WorldPop), which is the main economic strength.

## Costs of interventions (A, validate)
Street tree planted and established: tens to low hundreds USD each plus 3-5 years of irrigation; shade structure at a stop: low thousands USD; e-bike hub with shade: low tens of thousands USD. Cairo constraints: scarce irrigation water, narrow pavements, kerb parking, informal vending, maintenance ownership. A tree that is not watered adds no shade.

## Evidence base to cite and verify
* Vegetation and water are the coolest land covers in this very data (trees 40.8 C, water 35.1 C vs built 45.5 C and desert 49.3 C median LST), LCZ 11 dense trees 37 C vs compact low-rise 44.5 C: about 7 C cooler surfaces under dense canopy.
* Heat and travel: studies link high temperature to lower walking and cycling and to less pleasant waiting (L). We did not find or test Cairo-specific ridership-vs-temperature data; a pilot with ticketing or counters is needed.
* Heat and health: heat is associated with excess mortality (L, cited in HeatCast).

## Challenging the idea
1. **The routing feature has small average impact (0.9 % exposure reduction on 704 real surveyed walking trips, 1.3 % on 245 generated walks).** Selling "cool routes" as the main benefit would be misleading; the defensible product is siting and prioritisation, and routing is a demo of the mechanism that pays off along waterfronts and parks.
2. LST is a surface temperature at 10:30-11:30, not felt temperature; afternoon peaks are higher and shaded pedestrians can feel far cooler than the surface suggests. No Cairo ground truth was used.
3. Building shade at 15:00 in July is small (mean ground shade 4 % from building footprints with biased-low heights): sun is high, shade comes mostly from canopy and arcades that the 30 m data cannot see.
4. Desert is hotter than the city: the "urban heat island" framing would fail with Cairo audiences who know the Nile valley is cooler. We say so.
5. Population-weighting makes new-city districts (10 Ramadan, 6 October) look worst because they are sparse, bare-ground-surrounded; they are not where the most people suffer in absolute terms. Show both rate and absolute exposed population.
6. WorldPop is modelled, GBA heights are biased low, the walk network misses west of lon 31.0 (6th of October partially) and informal paths.
7. Governance risk: shade assets decay without a maintenance owner; the business case needs an operator contract, not just a siting map.
