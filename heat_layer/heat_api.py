"""heat_api: read-only access to the Cairo heat-exposure data product (GIW26 cairo-heat-walk).

    import sys; sys.path.insert(0, "/Users/khalid/projects/_shared_data/heat")
    import heat_api as h
    h.cell_lookup(x, y)                    # dict for the 100 m cell containing a UTM 36N (EPSG:32636) point
    h.route_exposure(linestring_utm36n)    # exposure summary of a walking path (shapely LineString, metres)
    h.pv_cell_temperature(poa_wm2, t_air_c, wind_ms=1.0, x=None, y=None)  # Faiman cell temp, optional local LST uplift

All coordinates are metres in EPSG:32636. LST is *surface* temperature at ~10:30-11:30 local (Landsat overpass),
NOT air temperature and NOT felt temperature. See README.md.
Dependencies: numpy, pandas, pyarrow, rasterio, shapely.
"""
from __future__ import annotations
import os, functools
import numpy as np, pandas as pd, rasterio
from shapely.geometry import LineString

_DIR = os.path.dirname(os.path.abspath(__file__))
WALK_SPEED_MS = 1.3          # m/s (4.7 km/h)
THRESHOLDS_C = (40.0, 45.0, 50.0)
CELL_M = 100.0

@functools.lru_cache(maxsize=1)
def _cells():
    df = pd.read_parquet(os.path.join(_DIR, "heat_by_cell.parquet"))
    gx0 = float(np.floor(df.x.min() / CELL_M) * CELL_M) - CELL_M
    key = {(int(i), int(j)): k for k, (i, j) in enumerate(zip(((df.x - gx0) // CELL_M).astype(int), (df.y // CELL_M).astype(int)))}
    return df, gx0, key

@functools.lru_cache(maxsize=4)
def _raster(name):
    with rasterio.open(os.path.join(_DIR, name)) as s:
        return s.read(1).astype("float32"), s.transform

def _sample(name, x, y):
    a, t = _raster(name)
    c = np.floor((np.asarray(x) - t.c) / t.a).astype(int); r = np.floor((t.f - np.asarray(y)) / -t.e).astype(int)
    ok = (r >= 0) & (r < a.shape[0]) & (c >= 0) & (c < a.shape[1])
    out = np.full(np.shape(x), np.nan, "float32"); out[ok] = a[r[ok], c[ok]]
    return out

def cell_lookup(x: float, y: float) -> dict | None:
    """Heat attributes of the 100 m cell containing (x, y) [EPSG:32636 m]; None if outside the data or no valid LST."""
    df, gx0, key = _cells()
    k = key.get((int((x - gx0) // CELL_M), int(y // CELL_M)))
    if k is None: return None
    r = df.iloc[k].to_dict(); r["lst_p50_30m"] = float(_sample("lst_summer_day_p50_30m.tif", [x], [y])[0])
    return r

def route_exposure(line: LineString, speed_ms: float = WALK_SPEED_MS, step_m: float = 15.0) -> dict:
    """Exposure of a walking path. Samples the 30 m LST COGs every `step_m` metres.
    Returns length_m, minutes, lst_p50_mean, lst_p90_mean, lst_p50_max, minutes_above_{40,45,50}C (using the p50 composite),
    shade_frac_15h (mean building shade), shade_total_15h (building+tree canopy), sun_exposed_minutes_15h,
    lst_unc_c (1-sigma-ish, mean per-cell uncertainty, systematic part not reduced by averaging), exposure_index (degC-minutes above 35 C)
    and coverage (fraction of samples with valid LST)."""
    L = line.length
    n = max(2, int(np.ceil(L / step_m)) + 1)
    d = np.linspace(0, L, n); pts = np.array([line.interpolate(v).coords[0] for v in d])
    p50 = _sample("lst_summer_day_p50_30m.tif", pts[:, 0], pts[:, 1]); p90 = _sample("lst_summer_day_p90_30m.tif", pts[:, 0], pts[:, 1])
    df, gx0, key = _cells()
    ks = [key.get((int((x - gx0) // CELL_M), int(y // CELL_M))) for x, y in pts]
    def col(c):
        return np.array([df[c].iat[k] if k is not None else np.nan for k in ks], "float64")
    sh, shT, unc = col("shade_frac_15h"), col("shade_total_15h"), col("lst_unc_c")
    seg_min = (L / (n - 1)) / speed_ms / 60.0   # minutes represented by each sample
    ok = np.isfinite(p50)
    res = dict(length_m=float(L), minutes=float(L / speed_ms / 60), coverage=float(ok.mean()),
               lst_p50_mean=float(np.nanmean(p50)) if ok.any() else np.nan, lst_p90_mean=float(np.nanmean(p90)) if ok.any() else np.nan,
               lst_p50_max=float(np.nanmax(p50)) if ok.any() else np.nan,
               shade_frac_15h=float(np.nanmean(sh)) if np.isfinite(sh).any() else np.nan, shade_total_15h=float(np.nanmean(shT)) if np.isfinite(shT).any() else np.nan,
               lst_unc_c=float(np.nanmean(unc)) if np.isfinite(unc).any() else np.nan)
    for t in THRESHOLDS_C: res[f"minutes_above_{int(t)}C"] = float(np.mean(p50[ok] > t) * res["minutes"]) if ok.any() else np.nan
    res["sun_exposed_minutes_15h"] = float(res["minutes"] * (1 - res["shade_total_15h"])) if np.isfinite(res["shade_total_15h"]) else np.nan
    res["exposure_index"] = float(np.nansum(np.clip(p50 - 35, 0, None)) * seg_min)
    return res

def pv_cell_temperature(poa_wm2, t_air_c, wind_ms=1.0, x=None, y=None, u0=25.0, u1=6.84, lst_uplift_frac=0.0):
    """Faiman (2008) PV cell temperature: Tc = Ta + G / (u0 + u1*wind). Defaults u0=25 W/m2K, u1=6.84 W/m3sK (pvlib defaults, free-standing).
    If x,y given and lst_uplift_frac>0, the local ambient is raised by lst_uplift_frac * (local LST p50 - district-median LST p50),
    a *heuristic* for the urban-heat-island effect on air temperature (default 0 = off; air temperature is not LST)."""
    ta = np.asarray(t_air_c, float)
    if x is not None and lst_uplift_frac:
        c = cell_lookup(x, y); df = _cells()[0]
        if c: ta = ta + lst_uplift_frac * (c["lst_p50"] - float(df.lst_p50.median()))
    return ta + np.asarray(poa_wm2, float) / (u0 + u1 * np.asarray(wind_ms, float))
