"""Building density / area-weighted height / sun-geometry building shade on 30 m grid, via 5 m rasterisation.
Heights come from Global Building Atlas (GBA), known to be biased low -> shade is computed for heights x1.0 (base) and x1.5 (uncertainty bound).
Shadow = hull(footprint U footprint shifted by L along anti-solar azimuth), L=h/tan(elevation) capped at 150 m. Ground shade fraction = shaded non-roof pixels / non-roof pixels."""
import numpy as np, geopandas as gpd, pandas as pd, shapely, rasterio, pvlib
from rasterio.features import rasterize
from rasterio.transform import from_origin
from common import *
tf,W,H=grid(); S=6; res=5
X0,Y1=tf.c,tf.f
def sun(hour):
    t=pd.DatetimeIndex([f"2024-07-15 {hour:02d}:00"]).tz_localize("Africa/Cairo")
    p=pvlib.solarposition.get_solarposition(t,30.05,31.25); return float(p.apparent_elevation.iloc[0]),float(p.azimuth.iloc[0])
scen={"s15":(sun(15),1.0),"s15hi":(sun(15),1.5),"s17":(sun(17),1.0)}
for k,v in scen.items(): print(k,"elev %.1f az %.1f"%v[0],"hscale",v[1])
g=pd.concat([gpd.read_parquet(SHARED/f"processed/gba_cairo_layer{n}_utm36n.parquet",columns=["height","geometry"]) for n in (1,2)],ignore_index=True)
g["height"]=g.height.clip(lower=3.0)   # GBA 0 heights = unknown -> assume single storey
print(len(g)); geoms=g.geometry.values; hts=g.height.values; sidx=shapely.STRtree(geoms)
cb=np.array([288332.0,3301799.0,389662.0,3359135.0])  # building data coverage
out={k:np.full((H,W),np.nan,"float32") for k in ["bldg_frac","bldg_h","s15","s15hi","s17"]}
ROWS=200
for r0 in range(0,H,ROWS):
    r1=min(H,r0+ROWS); ytop=Y1-r0*30; ybot=Y1-r1*30
    box=shapely.box(X0-200,ybot-200,X0+W*30+200,ytop+200)
    idx=sidx.query(box); 
    if len(idx)==0: continue
    sub=geoms[idx]; h=hts[idx]
    ttf=from_origin(X0,ytop,res,res); shp=((r1-r0)*S,W*S)
    bl=rasterize([(gm,1) for gm in sub],out_shape=shp,transform=ttf,dtype="uint8",all_touched=False)
    bh=rasterize([(gm,float(v)) for gm,v in zip(sub,h)],out_shape=shp,transform=ttf,dtype="float32",all_touched=False)
    def blk(a): return a.reshape(r1-r0,S,W,S).mean((1,3))
    out["bldg_frac"][r0:r1]=blk(bl.astype("float32")); 
    hs=blk(bh); bf=out["bldg_frac"][r0:r1]; out["bldg_h"][r0:r1]=np.where(bf>0.02,hs/np.maximum(bf,1e-6),0)
    for k,((el,az),sc) in scen.items():
        L=np.minimum(h*sc/np.tan(np.radians(el)),150.0)
        dx=-np.sin(np.radians(az))*L; dy=-np.cos(np.radians(az))*L
        moved=shapely.transform(sub,lambda c:c) if False else None
        # translate each footprint by its own vector
        sh=[shapely.affinity.translate(gm,dxx,dyy) for gm,dxx,dyy in zip(sub,dx,dy)] if False else None
        shifted=np.empty(len(sub),dtype=object)
        for i,gm in enumerate(sub): shifted[i]=shapely.transform(gm,lambda c,a=dx[i],b=dy[i]:c+np.array([a,b]))
        hull=shapely.convex_hull(shapely.union(sub,shifted))
        sm=rasterize([(gm,1) for gm in hull],out_shape=shp,transform=ttf,dtype="uint8",all_touched=False)
        shade=((sm==1)&(bl==0)).astype("float32"); ground=(bl==0).astype("float32")
        out[k][r0:r1]=blk(shade)/np.maximum(blk(ground),1e-3)
    print("strip",r0,len(idx),flush=True)
# mask outside building coverage
xs=X0+(np.arange(W)+.5)*30; ys=Y1-(np.arange(H)+.5)*30
m=(ys[:,None]>=cb[1])&(xs[None,:]>=cb[0])&(xs[None,:]<=cb[2])&(ys[:,None]<=cb[3])
for k in out: out[k][~m]=np.nan
prof=dict(driver="GTiff",height=H,width=W,count=len(out),dtype="float32",crs=f"EPSG:{EPSG}",transform=tf,compress="deflate",predictor=3,nodata=np.nan,tiled=True)
PROC.mkdir(exist_ok=True)
with rasterio.open(PROC/"static_30m.tif","w",**prof) as d:
    for i,(k,a) in enumerate(out.items(),1): d.write(a,i); d.set_band_description(i,k)
for k,a in out.items(): print(k,np.nanmean(a),np.nanpercentile(a,[50,90,99]))
