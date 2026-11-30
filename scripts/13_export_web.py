"""Export web assets: heat PNG overlays (EPSG:3857), contracted walk graph (binary), districts geojson, hotspots, summaries."""
import numpy as np, pandas as pd, geopandas as gpd, rasterio, json, struct, gzip
from rasterio.warp import reproject, Resampling, calculate_default_transform
from rasterio.transform import array_bounds
from matplotlib import colormaps
from PIL import Image
from pyproj import Transformer
from common import *
WEB=ROOT/"web/data"; WEB.mkdir(parents=True,exist_ok=True)
# ---- heat overlays
def overlay(tif,name,vmin,vmax,cmap="inferno",scale=2):
    with rasterio.open(PROC/tif) as s:
        dt,w,h=calculate_default_transform(s.crs,"EPSG:3857",s.width,s.height,*s.bounds,resolution=60)
        a=np.full((h,w),np.nan,"float32"); reproject(s.read(1),a,src_transform=s.transform,src_crs=s.crs,dst_transform=dt,dst_crs="EPSG:3857",resampling=Resampling.bilinear,src_nodata=np.nan,dst_nodata=np.nan)
        b=array_bounds(h,w,dt)
    t=np.clip((a-vmin)/(vmax-vmin),0,1); rgba=(colormaps[cmap](t)*255).astype("uint8"); rgba[...,3]=np.where(np.isfinite(a),215,0)
    Image.fromarray(rgba).quantize(96,method=Image.Quantize.FASTOCTREE).save(WEB/f"{name}.png",optimize=True)
    tr=Transformer.from_crs(3857,4326,always_xy=True); w0,s0=tr.transform(b[0],b[1]); e0,n0=tr.transform(b[2],b[3])
    return [w0,s0,e0,n0]
bounds=overlay("lst_summer_day_p50_30m.tif","lst_p50",32,52)
overlay("lst_summer_day_p90_30m.tif","lst_p90",34,56); overlay("lst_hottest_day_30m.tif","lst_hot",34,58); overlay("lst_winter_day_p50_30m.tif","lst_winter",10,28,"viridis")
cells=pd.read_parquet(PROC/"heat_by_cell.parquet")
sh=gpd.GeoDataFrame(cells[["cell_id"]],geometry=gpd.points_from_xy(cells.x,cells.y),crs=EPSG)
json.dump(dict(bounds=bounds),open(WEB/"meta.json","w"))
print("overlays done",bounds)
