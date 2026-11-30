"""Assemble the 100 m UTM36N heat_by_cell.parquet from 30 m rasters + WorldPop + LCZ + districts
+ Meta/WRI 1 m canopy height aggregates (15_fetch_canopy_meta.py) + ERA5-Land 2 m air temperature (16_air_temperature.py)."""
import numpy as np, pandas as pd, geopandas as gpd, rasterio, json
from rasterio.warp import transform as rtransform
from common import *
tf,W,H=grid()
def rd(p,b=1):
    with rasterio.open(p) as s: return s.read(b).astype("float32")
L={k:rd(PROC/f) for k,f in dict(p50="lst_summer_day_p50_30m.tif",p90="lst_summer_day_p90_30m.tif",sd="lst_summer_day_sd_30m.tif",n="lst_summer_day_n_30m.tif",hot="lst_hottest_day_30m.tif",win="lst_winter_day_p50_30m.tif",s2v="s2_ndvi_summer2024_30m.tif",s2b="s2_ndbi_summer2024_30m.tif").items()}
L["n"][L["n"]<0]=np.nan
with rasterio.open(PROC/"static_30m.tif") as s:
    for i,k in enumerate(["bldg_frac","bldg_h","s15","s15hi","s17"],1): L[k]=s.read(i)
with rasterio.open(PROC/"canopy_meta_30m.tif") as s:
    L["cm3"]=s.read(1); L["cm5"]=s.read(2); L["cmh"]=s.read(3)
wc=rasterio.open(PROC/"worldcover_30m.tif").read(1)
L["tree"]=(wc==10).astype("float32"); L["built"]=(wc==50).astype("float32"); L["water"]=(wc==80).astype("float32"); L["crop"]=(wc==40).astype("float32"); L["bare"]=(wc==60).astype("float32"); L["grass"]=((wc==30)|(wc==20)).astype("float32")
X0,Y1=tf.c,tf.f
# 100 m grid snapped to multiples of 100
gx0=np.floor(X0/100)*100; gy1=np.ceil(Y1/100)*100
nx=int(np.ceil((X0+W*30-gx0)/100)); ny=int(np.ceil((gy1-(Y1-H*30))/100))
xs=X0+(np.arange(W)+.5)*30; ys=Y1-(np.arange(H)+.5)*30
ci=np.floor((xs-gx0)/100).astype(int); cj=np.floor((gy1-ys)/100).astype(int)
CI,CJ=np.meshgrid(ci,cj); flat=(CJ*nx+CI).ravel()
def agg(a,how="mean"):
    v=a.ravel(); ok=np.isfinite(v)
    s=np.bincount(flat[ok],weights=v[ok],minlength=nx*ny); c=np.bincount(flat[ok],minlength=nx*ny)
    return np.where(c>=3,s/np.maximum(c,1),np.nan),c   # >=3 valid 30 m px (of ~11 per cell)
cols={}; cnt=None
for k in ["p50","p90","hot","win","sd","n","s2v","s2b","bldg_frac","bldg_h","s15","s15hi","s17","tree","built","water","crop","bare","grass","cm3","cm5","cmh"]:
    cols[k],c=agg(L[k]); 
    if k=="p50": cnt=c
df=pd.DataFrame({"lst_p50":cols["p50"],"lst_p90":cols["p90"],"lst_hottest_day":cols["hot"],"lst_winter_p50":cols["win"],"lst_sd_temporal":cols["sd"],"n_obs":cols["n"],
 "ndvi":cols["s2v"],"ndbi":cols["s2b"],
 "bldg_density":cols["bldg_frac"],"bldg_height_m":cols["bldg_h"],"shade_frac_15h":cols["s15"],"shade_frac_15h_hi":cols["s15hi"],"shade_frac_17h":cols["s17"],
 "tree_frac":cols["tree"],"builtup_frac":cols["built"],"water_frac":cols["water"],"crop_frac":cols["crop"],"bare_frac":cols["bare"],"grass_frac":cols["grass"],"n_px":cnt})
idx=np.arange(nx*ny); df["cell_id"]=idx; df["x"]=gx0+(idx%nx+.5)*100; df["y"]=gy1-(idx//nx+.5)*100
df=df[np.isfinite(df.lst_p50)].copy()
# uncertainty: retrieval error (USGS C2 ST ~ 1.5-2 K RMSE, we use 2.0) + sampling error of the median across scenes
df["lst_unc_c"]=np.sqrt(2.0**2+(1.25*df.lst_sd_temporal/np.sqrt(df.n_obs.clip(lower=1)))**2)
df["tree_shade_frac"]=df.tree_frac
df["shade_total_15h"]=1-(1-df.shade_frac_15h.fillna(0))*(1-df.tree_frac)   # building shade U canopy (independent overlap assumption)
df["shade_unc_15h"]=(df.shade_frac_15h_hi-df.shade_frac_15h).abs()
# Meta / WRI canopy height model (1 m, Maxar imagery 2009-2020, model output): share of ground under canopy >= 3 m / >= 5 m, mean canopy height.
# NaN where the tile sample has no data (thin strips at the grid edge). WorldCover tree_frac and shade_total_15h above are kept unchanged.
df["canopy_frac_meta"]=cols["cm3"][df.index]; df["canopy_frac_meta_ge5m"]=cols["cm5"][df.index]; df["canopy_h_meta_m"]=cols["cmh"][df.index]
df["shade_total_15h_meta"]=1-(1-df.shade_frac_15h.fillna(0))*(1-df.canopy_frac_meta)   # building shade U Meta canopy (independence ASSUMED); NaN where canopy is NaN
# ERA5-Land 2 m AIR temperature (0.1 deg reanalysis, about 9 km; Jun-Sep 2021-2025 means), value of the nearest grid point. Not derived from LST.
E5=pd.read_csv(PROC/"air_temp_era5land_points.csv")
from scipy.spatial import cKDTree
clon,clat=rtransform(f"EPSG:{EPSG}","EPSG:4326",df.x.values,df.y.values); _,ne=cKDTree(np.c_[E5.lon.values*np.cos(np.radians(30.05)),E5.lat.values]).query(np.c_[np.array(clon)*np.cos(np.radians(30.05)),np.array(clat)])
df["air_t2m_era5l_overpass"]=E5.t2m_overpass_mean.values[ne].astype("float32"); df["air_t2m_era5l_15h"]=E5.t2m_15h_mean.values[ne].astype("float32"); df["air_t2m_era5l_dailymax"]=E5.t2m_dailymax_mean.values[ne].astype("float32")
# population: WorldPop pixel centres -> 100 m cells (mass preserving)
with rasterio.open(RAW/"worldpop_egy_ppp_2020_cairo.tif") as s:
    a=s.read(1).astype("float64"); a[a<0]=0; r,c=np.indices(a.shape); lon,lat=s.xy(r.ravel(),c.ravel())
px,py=rtransform("EPSG:4326",f"EPSG:{EPSG}",lon,lat); pi=np.floor((np.array(px)-gx0)/100).astype(int); pj=np.floor((gy1-np.array(py))/100).astype(int)
ok=(pi>=0)&(pi<nx)&(pj>=0)&(pj<ny); pop=np.bincount((pj*nx+pi)[ok],weights=a.ravel()[ok],minlength=nx*ny)
df["pop"]=pop[df.cell_id.values]
# LCZ + districts
with rasterio.open(RAW/"lcz_cairo.tif") as s:
    lx,ly=rtransform(f"EPSG:{EPSG}","EPSG:4326",df.x.values,df.y.values); df["lcz"]=[v[0] for v in s.sample(zip(lx,ly))]
df.loc[df.lcz==0,"lcz"]=np.nan
adm=gpd.read_file(RAW/"adm2.geojson").to_crs(EPSG); adm=adm[adm.shapeName.notna()]
pts=gpd.GeoDataFrame(df[["cell_id"]],geometry=gpd.points_from_xy(df.x,df.y),crs=EPSG)
j=gpd.sjoin(pts,adm[["shapeName","shapeID","geometry"]],how="left",predicate="within").drop_duplicates("cell_id")
df=df.merge(j[["cell_id","shapeName","shapeID"]].rename(columns={"shapeName":"district","shapeID":"district_id"}),on="cell_id",how="left")
df=df.reset_index(drop=True)
import os
for dst in (HEAT/"heat_by_cell.parquet",PROC/"heat_by_cell.parquet"):      # write to a temporary name, then rename: readers never see a partial file
    tmp=dst.with_suffix(".parquet.tmp"); df.to_parquet(tmp,index=False); os.replace(tmp,dst)
json.dump(dict(gx0=gx0,gy1=gy1,nx=nx,ny=ny,cell=100),open(PROC/"grid100.json","w"))
print(df.shape,df.describe().T[["count","mean","min","max"]].round(2))
print("pop total in cells",df["pop"].sum())
