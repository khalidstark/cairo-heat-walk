"""Composite per-pixel LST stats from the cropped scenes (summer 2021-25, winter 2020-25) -> COGs in EPSG:32636, Celsius."""
import numpy as np, glob, rasterio, json, pandas as pd, collections
from rasterio.shutil import copy as rcopy
from common import *
tf,W,H=grid()
def load(season):
    fs=sorted(glob.glob(str(RAW/f"scenes/{season}_*.npz")))
    meta=[]
    for f in fs:
        z=np.load(f); meta.append((f,str(z["dt"]),float(z["cc"])))
    return meta
def write(name,a,dtype="float32",nodata=np.nan):
    p=dict(driver="GTiff",height=H,width=W,count=1,dtype=dtype,crs=f"EPSG:{EPSG}",transform=tf,compress="deflate",predictor=3 if dtype=="float32" else 2,nodata=nodata,tiled=True,blockxsize=256,blockysize=256)
    tmp=PROC/(name+".tmp.tif")
    with rasterio.open(tmp,"w",**p) as d: d.write(a.astype(dtype),1)
    rcopy(tmp,PROC/name,driver="COG",compress="deflate",overview_resampling="average",predictor=3 if dtype=="float32" else 2); tmp.unlink()
def stats(season,keys=("lst",),pct=(50,90),chunk=200):
    meta=load(season); n=len(meta); print(season,n,"scenes")
    outs={f"p{p}":np.full((H,W),np.nan,"float32") for p in pct}; outs["n"]=np.zeros((H,W),"int16"); outs["sd"]=np.full((H,W),np.nan,"float32")
    ndv=np.full((H,W),np.nan,"float32"); ndb=np.full((H,W),np.nan,"float32")
    zs=[np.load(f) for f,_,_ in meta]
    for r0 in range(0,H,chunk):
        r1=min(H,r0+chunk)
        st=np.stack([z["lst"][r0:r1].astype("float32") for z in zs])
        # discard physically implausible values (undetected cloud/water edge): < 5 C or > 75 C in summer
        st[(st<5)|(st>75)]=np.nan
        cnt=np.isfinite(st).sum(0); ok=cnt>=3
        outs["n"][r0:r1]=cnt
        srt=np.sort(st,axis=0); c=np.maximum(cnt,1)
        def pick(p):
            pos=(c-1)*p/100.0; lo=np.floor(pos).astype(int); hi=np.minimum(lo+1,c-1); fr=pos-lo
            a_=np.take_along_axis(srt,lo[None],0)[0]; b_=np.take_along_axis(srt,hi[None],0)[0]; return a_*(1-fr)+b_*fr
        for p in pct: outs[f"p{p}"][r0:r1]=np.where(ok,pick(p),np.nan)
        with np.errstate(all="ignore"): sd=np.nanstd(st,0)
        outs["sd"][r0:r1]=np.where(ok,sd,np.nan)
        print(r0,end=" ",flush=True)
    return outs,ndv,ndb,meta,zs
s,ndv,ndb,meta,zs=stats("summer")
write("lst_summer_day_p50_30m.tif",s["p50"]); write("lst_summer_day_p90_30m.tif",s["p90"])
write("lst_summer_day_sd_30m.tif",s["sd"]); write("lst_summer_day_n_30m.tif",s["n"],"int16",-1)
# hottest day: group same-date scenes, score on the urban-core box median
xs=tf.c+(np.arange(W)+.5)*30; ys=tf.f-(np.arange(H)+.5)*30
core=(xs[None,:]>320000)&(xs[None,:]<350000)&(ys[:,None]>3318000)&(ys[:,None]<3340000)
bydate=collections.defaultdict(list)
for (f,dt,cc),z in zip(meta,zs): bydate[dt[:10]].append(z)
rows=[]
for d,l in bydate.items():
    a=np.nanmean(np.stack([z["lst"].astype("float32") for z in l]),0)
    cov=np.isfinite(a[core]).mean(); rows.append((d,len(l),cov,float(np.nanmedian(a[core])) if cov>0 else np.nan,float(np.nanmean(np.isfinite(a)))))
df=pd.DataFrame(rows,columns=["date","n_scenes","core_cover","core_median_C","grid_cover"]).sort_values("date"); df.to_csv(ROOT/"outputs/summer_scene_dates.csv",index=False)
good=df[df.core_cover>=0.8].sort_values("core_median_C",ascending=False); print(good.head(5))
hd=good.iloc[0].date; print("hottest day",hd)
a=np.nanmean(np.stack([z["lst"].astype("float32") for z in bydate[hd]]),0); write("lst_hottest_day_30m.tif",a)
json.dump({"hottest_date":hd,"core_median_C":float(good.iloc[0].core_median_C),"n_summer_scenes":len(meta)},open(PROC/"hottest_day.json","w"))
w,_,_,wm,_=stats("winter",pct=(50,))
write("lst_winter_day_p50_30m.tif",w["p50"]); write("lst_winter_day_n_30m.tif",w["n"],"int16",-1)
print("done")
