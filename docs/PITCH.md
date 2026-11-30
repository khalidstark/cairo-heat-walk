# Cairo Cool Walk: pitch

## Problem
Greater Cairo (about 22 M people in our bbox by WorldPop 2020) walks to microbuses, metro and feeder hubs on streets where midday ground surface temperatures routinely pass 45 C. Walk legs of 1.5-3 km are the first/last-mile gap that micromobility and microbus planning try to close. Heat is rarely in those models. We built the heat layer they share, and asked three decision questions: where is it hottest for the most people, can a pedestrian route around it, and where should a limited number of shade/tree/e-bike hubs go.

## Data (all real; see DATA_SOURCES.md)
Landsat 8/9 Collection 2 Level-2 ST (179 summer + 64 winter cloud-masked scenes, 2020-2025, 30 m), Sentinel-2 NDVI/NDBI, ESA WorldCover, Demuzere LCZ, Global Building Atlas footprints, WorldPop, OSM walk network (1.9 M edges), geoBoundaries districts, NASA POWER air temperature. HeatCast (SIGSPATIAL 2026) supplied the recipe: lowest-cloud Landsat scenes, QA_PIXEL masking, NDVI/NDBI auxiliaries, LCZ-stratified reporting. Its US-only data and next-month forecasting are not transferable to Cairo, so we do not forecast.

## Method
1. Per-pixel median and p90 summer LST, hottest-day and winter composites (EPSG:32636 COGs). Uncertainty = 2 C retrieval error plus sampling error of the median.
2. 100 m cell product: LST, NDVI/NDBI, building density, 15:00 and 17:00 building shade from pvlib sun geometry (heights x1.0 and x1.5 as an uncertainty bound), tree canopy, population, LCZ, district.
3. Heat-penalised shortest path on the walk graph; sweeping lambda gives the time/exposure Pareto front (docs/OR_MODEL.md).
4. Heat-weighted maximum-coverage MILP for shade/tree/e-bike hub siting, with greedy, top-score, population-only and random baselines.
5. LightGBM prediction of 100 m LST from NDVI, NDBI, building density, height, shade and land cover with spatial block cross-validation.

## Results (numbers from outputs/)
* **Cairo is not a classic daytime urban heat island.** Median summer LST: bare desert 49.3 C, built-up 45.5 C, cropland 41.1 C, trees 40.8 C, water 35.1 C. Built cells are about +6 C against irrigated cropland and about -4 C against desert. The risk is "everything not green or blue", plus very large low-rise (warehouse/industrial) fabric at 47 C versus 44-45 C for compact low/midrise and 37 C for dense trees (LCZ 11).
* **Hottest districts (population-weighted summer LST, qism with > 20 k people):** 10 Ramadan 1 (48.8 C, 99 % of residents on > 45 C ground), Al Tibbin (48.6), 6 October-2 (47.7), Nuzha, Abour, Gamaliyya, Madinat Nasr-2, Al Sharabiyya, Bulaq, Minshat Nasir (46-47). Coolest: Al-Bagur 40.7, Ashmun, Mashtul Al-Suq, Tukh, Duqqi (about 42-43), Maadi 43.1. Summer minus winter LST is about 24 C everywhere.
* **Air temperature link:** across 57 clear scenes, urban-core median LST = 15.4 + 0.83 x T2m at overpass (R2 0.64, NASA POWER); LST is on average 9.4 C above the 2 m air temperature. Summer 12 UTC (15:00 local) air temperature averages 38.3 C, p90 41.1 C.
* **Cool vs fast route (245 sampled feeder walks, 0.8-2.5 km, <= 25 % detour allowed):** mean exposure reduction only 1.3 % (median 0.1 %, p90 4 %, max 19 %), +1 % walking time. Minutes above 45 C surface: 10.3 fast vs 9.1 cool out of about 31 min. **Honest reading: rerouting barely helps because the street fabric is uniformly hot at 30 m; where it does help (about 1 in 10 pairs) is along river, canal and park edges.** Mitigation has to add shade and green, not just route around heat.
* **Siting (MILP, 400 m catchments, heat-exposed-walker weights):** 100 sites reach 22.2 % of heat-exposed weight (greedy 21.7 %, population-only MILP 21.6 %, top-score 7.1 %, random 12.8 %). The MILP beats greedy slightly and clearly beats naive ranking; the gain from heat weighting versus population-only is small in absolute terms because population and heat are correlated.
* **ML:** spatial 3 km-block CV on 100 m cells: LightGBM R2 0.84, RMSE 1.70 C, MAE 1.29 (target SD 4.19 C); ridge 0.79; NDVI-only 0.53; random K-fold 0.84 (little leakage at 100 m); without land-cover fractions 0.82; 6 km blocks 0.83. NDBI dominates feature gain (SWIR is itself a bare-soil/built proxy, so this is predictive, not causal).

## What we verified vs assumed
Verified: scene counts, composites, all numbers above, route and MILP outputs. Assumed: 35 C reference for excess heat, 1.3 m/s walking speed, 400 m catchment (Euclidean), tree canopy shade united with building shade under independence, GBA heights x1.5 as an upper bound. Not validated: any ground temperature measurement, thermal comfort (UTCI/MRT), 10:30 overpass vs mid-afternoon peak, shade from arcades/awnings.

## 10-minute video storyboard
0:00 Hook: a 2 km walk to a microbus stop at 1 pm, two thermometers (air vs ground). 0:45 What Landsat sees: the 30 m summer map; "this is ground, not air". 2:00 Data and method in one slide (HeatCast recipe, no forecasting claim). 3:00 City story: desert is hotter than the city; green/blue cells are the cool islands; LCZ bars. 4:00 District ranking and population exposure. 5:00 Live demo: click A and B, cool vs fast, Pareto curve, detour slider; show a pair with 15 % gain and a pair with none. 6:30 The honest finding: routing is not enough. 7:00 Siting MILP: 100 hubs, baselines. 8:00 Links to microbus walk legs, e-bike hubs, rooftop PV derating (shared API). 9:00 Business model and risks. 9:45 Ask.
