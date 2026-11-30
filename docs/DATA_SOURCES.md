# Data sources (real data only)

Access date for everything below: 2026-11-30. Study area: Greater Cairo bbox lon 30.8-31.9, lat 29.7-30.4, reprojected to EPSG:32636 (UTM 36N).
Raw downloads are git-ignored (`data/raw/`); fetch scripts in `scripts/` re-create them. Small processed outputs are committed.

| Dataset | What we used | URL / access | Licence | Size on disk |
|---|---|---|---|---|
| Landsat 8/9 Collection 2 Level-2 (USGS/NASA) | ST_B10 surface temperature (scale 0.00341802, offset 149 K), QA_PIXEL cloud/shadow/snow mask, SR red/NIR/SWIR1 for NDVI/NDBI. 179 summer scenes (Jun-Sep 2021-2025, scene cloud < 10 %), 64 winter scenes (Dec-Feb 2020/21-2024/25) over WRS-2 paths/rows 176/039, 176/040, 177/039. | Microsoft Planetary Computer STAC `landsat-c2-l2` https://planetarycomputer.microsoft.com/api/stac/v1 (no login; `scripts/01_search_landsat.py`, `02_fetch_scenes.py`) | USGS public domain | raw cropped scenes ~3.9 GB (deleted after compositing); composites ~120 MB |
| Sentinel-2 L2A (ESA/Copernicus) | B04, B08, B11 + SCL, 20 clearest scenes Jun-Sep 2024 (cloud < 3 %), NDVI and NDBI medians at 30 m | Planetary Computer `sentinel-2-l2a` | Copernicus open licence | 62 MB (processed) |
| ESA WorldCover 2021 v200 | land cover (tree 10, shrub 20, grass 30, crop 40, built 50, bare 60, water 80) | Planetary Computer `esa-worldcover` | CC BY 4.0 | 0.9 MB |
| Global Local Climate Zone map (Demuzere et al. 2022, v3 `lcz_filter_v3.tif`) | 100 m LCZ labels, cropped by HTTP range request | https://zenodo.org/records/8419340 (CC BY 4.0) | CC BY 4.0 | 0.08 MB |
| Global Building Atlas (GBA) via `_shared_data/processed/gba_cairo_layer{1,2}_utm36n.parquet` | 3.2 M footprints + heights; heights are biased LOW (GBA) and are used (a) for relative density and (b) for building shadow with a x1.5 height sensitivity bound | shared by teammates (`/Users/khalid/projects/_shared_data`) | GBA licence (ODbL-compatible; cite Zhu et al.) | read-only |
| WorldPop 2020 population (egy_ppp_2020, 100 m, UN-adjusted? no: unconstrained top-down) | people per 100 m cell | https://data.worldpop.org/GIS/Population/Global_2000_2020/2020/EGY/egy_ppp_2020.tif (copy from `cairo-hospital-ev-hubs/data/raw/worldpop/`, read-only) | CC BY 4.0 | 1.9 MB crop |
| OSM pedestrian network | 1.70 M nodes, 1.92 M edges from Geofabrik Egypt PBF via OSMnx, produced by `cairo-lastmile-micromobility` (read-only copy) | https://download.geofabrik.de/africa/egypt-latest.osm.pbf | ODbL (c) OpenStreetMap contributors | read-only |
| geoBoundaries gbOpen EGY ADM2 (2020) | 89 qism/markaz polygons in the bbox for district statistics | https://www.geoboundaries.org/api/current/gbOpen/EGY/ADM2/ | CC BY 3.0 IGO | 8 MB |
| NASA POWER hourly (T2M, WS10M, ALLSKY_SFC_SW_DWN) | Cairo point 31.25E 30.05N, 2021-2025, UTC | https://power.larc.nasa.gov/api/temporal/hourly/point | NASA open data | 0.7 MB |
| Paper | HeatCast (Guerrero et al., ACM SIGSPATIAL 2026, RES_018), MIT, https://doi.org/10.57967/hf/9889 | methods only: lowest-cloud Landsat C2L2 scenes, QA_PIXEL masking, NDVI/NDWI/NDBI/albedo channels, LCZ-stratified evaluation. HeatCast data are US-only, so we reuse the recipe, not the data. | | |

Not used: ERA5-Land (needs CDS login), Dynamic World (needs Earth Engine login), OSM Overpass (rate-limited / timing out; the Geofabrik-derived network is used instead).
