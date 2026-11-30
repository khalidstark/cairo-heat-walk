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
def overlay(tif,name,vmin,vmax,cmap="inferno",scale=2,resampling=Resampling.bilinear):
    with rasterio.open(PROC/tif) as s:
        dt,w,h=calculate_default_transform(s.crs,"EPSG:3857",s.width,s.height,*s.bounds,resolution=60)
        a=np.full((h,w),np.nan,"float32"); reproject(s.read(1),a,src_transform=s.transform,src_crs=s.crs,dst_transform=dt,dst_crs="EPSG:3857",resampling=resampling,src_nodata=np.nan,dst_nodata=np.nan)
        b=array_bounds(h,w,dt)
    t=np.clip((a-vmin)/(vmax-vmin),0,1); rgba=(colormaps[cmap](t)*255).astype("uint8"); rgba[...,3]=np.where(np.isfinite(a),215,0)
    Image.fromarray(rgba).quantize(96,method=Image.Quantize.FASTOCTREE).save(WEB/f"{name}.png",optimize=True)
    tr=Transformer.from_crs(3857,4326,always_xy=True); w0,s0=tr.transform(b[0],b[1]); e0,n0=tr.transform(b[2],b[3])
    return [w0,s0,e0,n0]
bounds=overlay("lst_summer_day_p50_30m.tif","lst_p50",32,52)
overlay("lst_summer_day_p90_30m.tif","lst_p90",34,56); overlay("lst_hottest_day_30m.tif","lst_hot",34,58); overlay("lst_winter_day_p50_30m.tif","lst_winter",10,28,"viridis")
cells=pd.read_parquet(PROC/"heat_by_cell.parquet")
sh=gpd.GeoDataFrame(cells[["cell_id"]],geometry=gpd.points_from_xy(cells.x,cells.y),crs=EPSG)
# ---- air temperature (real, never mixed into the LST layers): ERA5-Land 0.1 deg summer mean at 15:00 local, drawn as its native
# grid cells (nearest neighbour, no smoothing) on the SAME colour scale as the summer LST layer, plus the measured airport station.
from rasterio.transform import from_origin
E=pd.read_csv(PROC/"air_temp_era5land_points.csv"); lons=np.sort(E.lon.unique()); lats=np.sort(E.lat.unique())[::-1]
ag=E.pivot(index="lat",columns="lon",values="t2m_15h_mean").loc[lats,lons].values.astype("float32")
with rasterio.open(PROC/"air_t2m_era5land_15h_0p1deg.tif","w",driver="GTiff",height=len(lats),width=len(lons),count=1,dtype="float32",crs="EPSG:4326",transform=from_origin(lons[0]-.05,lats[0]+.05,.1,.1),nodata=np.nan) as d_: d_.write(ag,1)
air_bounds=overlay("air_t2m_era5land_15h_0p1deg.tif","air_15h",32,52,resampling=Resampling.nearest)
rel=json.load(open(ROOT/"outputs/air_temp_relation.json")); st=rel["station_heca"]; e5=rel["era5_land"]
json.dump(dict(source_grid="ERA5-Land hourly 2 m temperature (0.1 deg reanalysis) via Open-Meteo archive API, Jun-Sep 2021-2025",source_station=st["source"],
    points=[dict(lon=float(r.lon),lat=float(r.lat),t15=round(r.t2m_15h_mean,2),tov=round(r.t2m_overpass_mean,2),tmax=round(r.t2m_dailymax_mean,2)) for r in E.itertuples()],
    station=dict(lon=st["lon"],lat=st["lat"],t15=round(st["summer_2021_2025"]["h15_local_12utc_mean"],2),tov=round(st["summer_2021_2025"]["overpass_08_09utc_mean"],2),tmax=round(st["summer_2021_2025"]["dailymax_mean"],2),
        lst_minus_air=round(st["lst_vs_air_at_overpass"]["mean_LST_minus_air"],2),n_scenes=st["lst_vs_air_at_overpass"]["n_scenes"])),open(WEB/"air.json","w"),separators=(",",":"))
json.dump(dict(bounds=bounds,air_bounds=air_bounds),open(WEB/"meta.json","w"))
print("overlays done",bounds)
