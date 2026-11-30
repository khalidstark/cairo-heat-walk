# cairo-heat-walk: Cairo heat exposure and cool walking (GIW26)

Heat layer for the GIW26 hackathon (Greater Cairo). Real data only, see docs/DATA_SOURCES.md.

* `scripts/` numbered pipeline (01 search Landsat ... 14 web export). `heat_layer/` heat_api.py (shared API) and walkmodel.py (routing).
* Shared output: `/Users/khalid/projects/_shared_data/heat/` (README there states units and caveats).
* `web/` static app (MapLibre + deck.gl): `cd web && python3 -m http.server 47213`.
* `docs/` PITCH.md, BUSINESS_MODEL.md, OR_MODEL.md, DATA_SOURCES.md, img/ screenshots. `outputs/` result tables.

Headline: Cairo is not a classic daytime heat island (desert 49 C, built 45 C, cropland 41 C, trees 41 C, water 35 C median summer LST); rerouting reduces exposure by only about 1 % on average (up to 19 % on waterfront/park pairs), so shade and trees siting (MILP) is the lever. LightGBM LST prediction R2 0.84 (3 km spatial-block CV).
Landsat LST is surface temperature at 10:30-11:30 local, not air or felt temperature.
