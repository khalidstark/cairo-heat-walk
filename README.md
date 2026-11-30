# cairo-heat-walk: Cairo heat exposure and cool walking (GIW26)

People in Greater Cairo walk to microbuses, metro and feeder hubs on streets where the midday ground surface routinely passes 45 C, and heat is rarely part of mobility planning. This repo builds a heat layer for the GIW26 hackathon from Landsat 8/9 land-surface temperature (179 summer scenes, 2021-2025, 30 m) and asks three questions: where is it hottest for the most people, can a pedestrian route around it, and where should a limited number of shade, tree or e-bike hubs go. Sources, and what is measured, modelled, generated or assumed, are in `docs/DATA_SOURCES.md`.

**Landsat LST is surface temperature at 10:30-11:30 local, not air or felt temperature.** It is the temperature of the ground and roofs. Afternoon peaks are higher, and a shaded pedestrian can feel far cooler than the surface suggests.

![Summer median land-surface temperature over Greater Cairo in the web app](docs/img/app-desktop.jpg)

*Web app, summer-typical layer (per-pixel median LST). The Nile, cropland and parks are the cool areas; the desert edge is hotter than the city.*

| | |
|---|---|
| ![Fast vs cool route with result cards](docs/img/app-route-card.jpg) | ![Hot spots tab: 100 MILP sites](docs/img/app-hotspots.jpg) |
| Route view: fastest (orange) vs cool (green) route with the time/exposure trade-off curve. **This pair runs along the Nile and is one of the best cases (15% lower exposure for 14% more time). The average gain is 0.9% over 704 real surveyed walking trips and 1.3% over 245 generated ones.** The demo link fills the A and B boxes and zooms to the route. | Hot spots tab: the 100 sites chosen by the siting MILP (400 m catchments), ranked by heat-exposed people reached. |
| ![Districts tab](docs/img/app-districts.jpg) | <img src="docs/img/app-mobile.png" width="210" alt="Mobile map view"> <img src="docs/img/app-mobile-route.png" width="210" alt="Mobile route view"> |
| Districts tab: population-weighted summer surface temperature per district (qism), hottest first, with the share of residents on ground above 45 C. | Mobile layout (390 px): map with bottom sheet, and the same route. |

![Air 15:00 layer and the About tab](docs/img/app-air-layer.jpg)

*"Air 15:00" layer: ERA5-Land 2 m air temperature (summer mean at 15:00, cells of about 9 km) on the same colour scale as the surface layers, with the About tab stating what is measured, modelled and assumed. Air is 33-37 C where the ground reads 41-49 C.*

Screenshots retaken 2026-11-30 after the real-data revision. The repo has no separate analysis figures; result tables are in `outputs/`.

## Key results

All numbers are from `outputs/`; narrative in `docs/PITCH.md`.

Headline: Cairo is not a classic daytime heat island (desert 49 C, built 45 C, cropland 41 C, trees 41 C, water 35 C median summer LST); rerouting reduces exposure by only about 1 % on average (0.9 % on 704 real surveyed walking trips; up to 30 % on waterfront/park pairs), so shade and trees siting (MILP) is the lever. LightGBM LST prediction R2 0.84 (3 km spatial-block CV).

| Result | Number | File |
|---|---|---|
| Median summer LST by land cover | bare desert 49.3 C, built-up 45.5 C, cropland 41.1 C, trees 40.8 C, water 35.1 C | `outputs/landcover_stats.csv` |
| Built-up vs surroundings | about +6 C against irrigated cropland, about -4 C against desert | same |
| By local climate zone | large low-rise 47.1 C, compact low-rise 44.5 C, compact midrise 44.3 C, dense trees 37.0 C | `outputs/lcz_stats.csv` |
| Hottest districts (population-weighted, more than 20 k people) | 10 Ramadan 1 48.8 C (99% of residents on ground above 45 C), Al Tibbin 48.6 C, 6 October-2 47.7 C | `outputs/district_stats.csv` |
| Summer minus winter LST | bare desert 24.3 C, built-up 22.7 C, cropland 18.8 C, water 15.5 C | `outputs/landcover_stats.csv` |
| Air temperature, measured (Cairo airport station, NOAA ISD, summers 2021-2025) | mean 30.8 C at the overpass hour, 34.5 C at 15:00, mean daily maximum 35.0 C (p90 38.0 C) | `outputs/air_temp_relation.json` |
| LST minus air temperature at overpass | 13.8 C against the station (53 clear scenes, range 8.7-16.8; LST = 22.2 + 0.73 x T_air, R2 0.51); 12.8 C against ERA5-Land; 9.4 C against NASA POWER, which reads 4-5 C warmer than the station | same, `outputs/air_temp_station_vs_lst.csv` |
| Cool vs fast route, 704 real walking trips (TfC OD survey ends, modelled routes), detour up to 25% | exposure reduction **mean 0.9%, median 0.0%**, p90 2.2%, max 30%; walking time +0.8%. Minutes above 45 C surface: 6.2 fast vs 5.5 cool, out of about 21 min. 4.8% of pairs (34) gain more than 5% | `outputs/cool_vs_fast_summary.json` (`tfc_walk_trips`), `cool_vs_fast_pairs_tfc_walk.csv` |
| Same, 245 generated walks of 0.8-2.5 km (random origins and bearings) | mean 1.3%, median 0.1%, p90 4%, max 19%; walking time +1.1%. Minutes above 45 C: 10.3 vs 9.1 of about 31 min. 8.2% of pairs (20) gain more than 5% | `outputs/cool_vs_fast_summary.json`, `cool_vs_fast_pairs.csv` |
| Siting, 100 sites, share of heat-exposed weight covered | MILP 22.1%, greedy 21.7%, population-only MILP 21.5%, top-score ranking 6.9%, random 12.7% | `outputs/siting_results.csv` |
| LST prediction at 100 m, 3 km spatial-block CV, 581,951 cells | LightGBM R2 0.84, RMSE 1.70 C, MAE 1.29 C (target SD 4.19 C); ridge 0.79; NDVI-only 0.53 | `outputs/ml_cv_results.json` |

What these results mean, stated plainly:

- **Rerouting barely helps.** The street fabric is uniformly hot at 30 m, so there is usually no cooler street to switch to. It helps along river, canal and park edges, in 4.8% of the real surveyed trips and 8.2% of the generated pairs. Mitigation has to add shade and green, not just route around heat.
- **Heat weighting changes the siting very little.** The heat-weighted MILP covers 22.1% against 21.5% for a population-only MILP, because population and heat are correlated. The MILP beats greedy only slightly (22.1% vs 21.7%). The clear gain is over naive top-score ranking (6.9%), which ignores spacing.
- **The "urban heat island" framing does not fit Cairo by day.** Desert is hotter than the city. The contrast that matters is vegetation and water against everything else.
- **The ML result is predictive, not causal.** NDBI dominates feature gain, and SWIR is itself a bare-soil/built proxy.

## Data sources

Access date 2026-11-30. Study area: bbox lon 30.8-31.9, lat 29.7-30.4, reprojected to EPSG:32636 (UTM 36N). Full table: `docs/DATA_SOURCES.md`.

| Source | What it is | Licence / date |
|---|---|---|
| Landsat 8/9 Collection 2 Level-2 (USGS/NASA) via Microsoft Planetary Computer | ST_B10 surface temperature, QA_PIXEL cloud mask, red/NIR/SWIR1. 179 summer scenes (Jun-Sep 2021-2025, scene cloud < 10%) on 123 dates, 64 winter scenes (Dec-Feb 2020/21-2024/25) | USGS public domain |
| Sentinel-2 L2A | NDVI and NDBI medians from the 20 clearest scenes, Jun-Sep 2024 | Copernicus open licence |
| ESA WorldCover 2021 v200 | land cover classes | CC BY 4.0 |
| Global Local Climate Zone map (Demuzere et al. 2022, v3) | 100 m LCZ labels | CC BY 4.0 |
| Global Building Atlas | 3.2 M footprints and heights (heights biased low) | GBA licence, cite Zhu et al. |
| WorldPop 2020 (unconstrained) | people per 100 m cell | CC BY 4.0 |
| OSM pedestrian network via Geofabrik and OSMnx | 1.70 M nodes, 1.92 M edges | ODbL, OpenStreetMap contributors |
| geoBoundaries gbOpen EGY ADM2 (2020) | 89 qism/markaz polygons in the bbox | CC BY 3.0 IGO |
| NOAA ISD global-hourly, Cairo International (623660) | measured hourly 2 m air temperature, 2021-2025 | NOAA open data |
| ERA5-Land via Open-Meteo archive API | reanalysis 2 m air temperature, 0.1 degree, 96 grid points, Jun-Sep 2021-2025 | Copernicus / CC BY 4.0 |
| Meta / WRI Global Canopy Height (1 m, imagery 2009-2020) | share of ground under tree canopy, aggregated to 30 m | CC BY 4.0 |
| Transport for Cairo OD survey | origin and destination points of 1,379 walking trips (704 routed) | CC BY-NC 4.0 |
| NASA POWER hourly | reanalysis 2 m air temperature, wind, irradiance at one Cairo point, 2021-2025 | NASA open data |
| HeatCast (Guerrero et al., ACM SIGSPATIAL 2026) | method recipe only; its data are US-only, so no forecasting is done here | MIT |

Not used: Dynamic World and Google 2.5D building heights (Earth Engine login), OSM Overpass (rate limits).

### What is not real, or is assumed

- **Surface temperature is not air temperature.** Measured air temperature from one station (Cairo airport) and ERA5-Land reanalysis are now shown alongside it, in the docs and in the app ("Air 15:00" layer and a comparison box on every route). They are not at street scale. No street-level air temperature, shade or thermal-comfort (UTCI, mean radiant temperature) measurement exists here, and none could be collected.
- **Assumed parameters:** 35 C reference for excess heat, 1.3 m/s walking speed, 400 m Euclidean catchment, 50% weight discount for existing shade in the siting, tree canopy shade combined with building shade under independence, GBA heights x1.5 as an upper bound for shade.
- **Generated, not observed:** the 245-pair route sample (random origins and bearings). The 704-pair sample uses real surveyed origin and destination points, but the path walked is not in the survey, so both routes are modelled.
- **Shade is modelled**, from building footprints and biased-low heights at 15:00 on 15 July, plus tree canopy from the Meta/WRI 1 m canopy height model (itself a model output from 2009-2020 imagery; mean canopy share 2.3% of all cells, 2.9% of built-up cells, against 5.5% and 3.4% for the WorldCover tree class, which is kept as a second column). It cannot see arcades or awnings. Mean modelled ground shade from buildings at 15:00 in July is 4%.
- **Population is modelled** (WorldPop), not a census count per cell.
- **Business figures are planning assumptions**, not quotes: intervention costs, contract prices and demand uplift are marked (A) in `docs/BUSINESS_MODEL.md`. Claims about heat and travel behaviour are from general literature recalled by the team (marked (L)) and must be re-checked before external use. No Cairo ridership-vs-temperature data was found or tested.

## Method in brief

Depth: `docs/OR_MODEL.md`, `docs/PITCH.md`.

1. **Composites.** Per-pixel median and 90th-percentile summer LST, hottest-day (2024-06-14) and winter composites, 30 m. Uncertainty per cell is about 2 C: retrieval error combined with the sampling error of the median.
2. **100 m cell product.** LST, NDVI/NDBI, building density, 15:00 and 17:00 building shade from pvlib sun geometry, tree canopy, population, LCZ, district.
3. **Heat-penalised shortest path.** Edge cost = time x (1 + lambda x excess / 10), where excess is surface temperature above 35 C. Dijkstra solves each lambda exactly; sweeping lambda over {0, 0.25, 0.5, 1, 2, 4, 8, 16} traces the supported part of the time/exposure Pareto front. Unsupported Pareto points are not found. The cool route is the lowest-exposure solution within a detour budget (25% in the app, adjustable).
4. **Siting MILP.** Heat-weighted maximum coverage: 39,211 demand cells, 4,000 candidate sites on a 200 m lattice, 400 m radius, weight = population x excess heat x a discount for existing shade. Solved with HiGHS through PuLP (relative gap 0.5%). Baselines: greedy, top-score, population-only MILP, random. Runs for K = 25, 50, 100, 200.
5. **Machine learning.** LightGBM predicts 100 m summer LST from NDVI, NDBI, building density, height, shade and land-cover fractions.

Validation of the ML model: spatial 3 km-block cross-validation (R2 0.84); 6 km blocks give 0.83; random K-fold gives 0.84 (little leakage at 100 m); without land-cover fractions 0.82. Error by LCZ is in `outputs/ml_error_by_lcz.csv`: worst on bare rock/paved (RMSE 4.27 C, bias +3.95 C).

## Business model and verdict

Depth: `docs/BUSINESS_MODEL.md`.

Who would pay: governorates and new-city authorities (district ranking, hub and tree siting list, before/after monitoring from free Landsat), transit and micromobility operators (shade at stops, hub priority), developers (cool-walkability score per block). Revenue model: a B2G subscription or one-off analytic contract per governorate, plus API access. Marginal data cost is near zero because all inputs are free, which is the main economic strength. All prices and intervention costs are unvalidated assumptions.

**Verdict.** The routing feature has a small average impact (0.9% exposure reduction on real surveyed walking trips, 1.3% on generated ones). Selling "cool routes" as the main benefit would be misleading. The defensible product is siting and prioritisation; routing is a demonstration of the mechanism that pays off along waterfronts and parks. Further risks stated in the docs: LST is not felt temperature; building shade at 15:00 in July is small; population weighting makes sparse new-city districts (10 Ramadan, 6 October) look worst although they are not where the most people are exposed in absolute terms; shade assets decay without a maintenance owner, and a tree that is not watered adds no shade. No customer or pilot has validated any of this.

## How to run

Web app (static files, no build step; needs internet for the MapLibre and deck.gl CDN scripts and the basemap):

```bash
cd web && python3 -m http.server 47213
# open http://127.0.0.1:47213
```

Tap the map twice to set A and B. A route can also be preloaded with `?demo=lon,lat;lon,lat`, for example `http://127.0.0.1:47213/?demo=31.20663,30.07498;31.22512,30.07756`; the A and B boxes then show the two points and the map zooms to the route. `?tab=hot|dist|about` opens a tab and `?layer=air_15h` (or `lst_p90`, `lst_hot`, `lst_winter`) picks the map layer.

Pipeline. Python environment:

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

Scripts run in number order. 01-05 download data (raw cropped Landsat scenes are about 3.9 GB). Some steps read sibling folders next to this repo (defaults in `scripts/common.py`, overridable with `CAIRO_PROJECTS_DIR`, `CAIRO_SHARED_DATA`, `CAIRO_WALKNET_DIR`, `CAIRO_TFC_DIR`): `_shared_data` (Global Building Atlas, shared heat output), the WorldPop raster in `cairo-hospital-ev-hubs`, the walk network in `cairo-lastmile-micromobility` and the TfC survey in `cairo-microbus-feeder`. Scripts 15 and 16 must run before 07 (07 reads the canopy aggregate and the ERA5-Land points); 16 runs again after 09 to add the station comparison to `outputs/air_temp_relation.json`.

```bash
.venv/bin/python scripts/01_search_landsat.py
.venv/bin/python scripts/02_fetch_scenes.py
.venv/bin/python scripts/03_static_features.py
.venv/bin/python scripts/04_fetch_ancillary.py
.venv/bin/python scripts/05_fetch_power.py
.venv/bin/python scripts/06_composite.py
.venv/bin/python scripts/15_fetch_canopy_meta.py      # Meta/WRI canopy, range requests, about 15 min
.venv/bin/python scripts/16_air_temperature.py       # NOAA ISD station + ERA5-Land (Open-Meteo)
.venv/bin/python scripts/07_assemble_cells.py
.venv/bin/python scripts/08_build_walk_graph.py
.venv/bin/python scripts/09_analysis.py
.venv/bin/python scripts/16_air_temperature.py       # again: 09 rewrites air_temp_relation.json
.venv/bin/python scripts/10_ml_downscale.py
.venv/bin/python scripts/11_siting_milp.py
.venv/bin/python scripts/12_route_experiment.py
.venv/bin/python scripts/13_export_web.py
.venv/bin/python scripts/14_export_graph_json.py
```

## Repo layout

* `scripts/` numbered pipeline (01 search Landsat ... 14 web export). `heat_layer/` heat_api.py (shared API) and walkmodel.py (routing).
* Shared output: `../_shared_data/heat/` (README there states units and caveats).
* `web/` static app (MapLibre + deck.gl): `index.html`, `app.js`, `data/` (LST overlays as PNG, contracted walk graph, districts, hot spots).
* `docs/` PITCH.md, BUSINESS_MODEL.md, OR_MODEL.md, DATA_SOURCES.md, img/ screenshots. `outputs/` result tables.
* `data/processed/` committed composites and small outputs; `data/raw/` and the larger processed files are git-ignored.

## Limitations

- LST is a surface temperature at 10:30-11:30 local, not air temperature and not felt temperature. Afternoon surface peaks are higher.
- Stated accuracy of the Landsat surface temperature product is about 1.5-2 K, worse near water edges, cloud edges and over bright desert.
- At 30 m, the data cannot resolve the two sides of a street, arcades, awnings or street trees. This is the main reason routing gains are small.
- Building heights are biased low; shade is an estimate.
- The walk network misses the area west of lon 31.0 (6th of October partially) and informal paths. Routes follow street centrelines.
- Catchments are Euclidean 400 m circles, not network walks.
- Exposure is an index (degC-minutes above 35 C surface). The comparison between routes is the useful part, not the absolute value.
- The 245 generated route pairs are not observed trips; the 704 surveyed trips have real end points but modelled paths.
- Population weighting favours sparse new-city districts; both rate and absolute exposed population should be shown.

## Data credits and licences

USGS/NASA Landsat via Microsoft Planetary Computer (public domain); ESA/Copernicus Sentinel-2; ESA WorldCover 2021 (CC BY 4.0); Demuzere et al. global LCZ map (CC BY 4.0); Global Building Atlas (Zhu et al.); WorldPop (CC BY 4.0); OpenStreetMap contributors via Geofabrik (ODbL); geoBoundaries (CC BY 3.0 IGO); NASA POWER. Method recipe: HeatCast, Guerrero et al., ACM SIGSPATIAL 2026 (MIT). Basemap in the app: OpenStreetMap contributors, CARTO.

The repo has no licence file for the code.
