"""OSM walk network (reused from the sibling cairo-lastmile-micromobility repo, read-only: OSMnx walk graph from Geofabrik Egypt PBF) + heat sampling per edge."""
import numpy as np, pandas as pd, rasterio, json
from pyproj import Transformer
from common import *
MIC=WALKNET
n=pd.read_parquet(MIC/"walk_nodes.parquet"); e=pd.read_parquet(MIC/"walk_edges.parquet")
t=Transformer.from_crs(4326,EPSG,always_xy=True); X,Y=t.transform(n.x.values,n.y.values)
id2i=pd.Series(np.arange(len(n)),index=n.osmid.values)
u=id2i.reindex(e.u.values).values; v=id2i.reindex(e.v.values).values; ok=~(np.isnan(u)|np.isnan(v))&(e.u.values!=e.v.values)
u=u[ok].astype(np.int64); v=v[ok].astype(np.int64); L=e.length.values[ok]; hw=e.highway.values[ok]
# dedupe undirected parallel edges (keep shortest)
a=np.minimum(u,v); b=np.maximum(u,v); df=pd.DataFrame(dict(a=a,b=b,L=L,hw=hw)).sort_values("L").drop_duplicates(["a","b"])
a=df.a.values; b=df.b.values; L=df.L.values; hw=df.hw.values
def samp(name):
    with rasterio.open(PROC/name) as s: arr=s.read(1); tf=s.transform
    out=[]
    for fx in (0,0.5,1):
        x=X[a]*(1-fx)+X[b]*fx; y=Y[a]*(1-fx)+Y[b]*fx
        c=np.floor((x-tf.c)/tf.a).astype(int); r=np.floor((tf.f-y)/-tf.e).astype(int)
        okk=(r>=0)&(r<arr.shape[0])&(c>=0)&(c<arr.shape[1]); o=np.full(len(x),np.nan,"float32"); o[okk]=arr[r[okk],c[okk]]; out.append(o)
    return np.nanmean(np.stack(out),0)
import warnings; warnings.filterwarnings("ignore")
T50=samp("lst_summer_day_p50_30m.tif"); T90=samp("lst_summer_day_p90_30m.tif")
cells=pd.read_parquet(PROC/"heat_by_cell.parquet"); g=json.load(open(PROC/"grid100.json"))
nx,ny=g["nx"],g["ny"]; grid=np.full(nx*ny,np.nan,"float32"); grid[cells.cell_id.values]=cells.shade_total_15h_meta.fillna(cells.shade_total_15h).values   # building shade U Meta 1 m canopy; WorldCover-based value where the canopy sample is missing
xm=(X[a]+X[b])/2; ym=(Y[a]+Y[b])/2; ci=np.floor((xm-g["gx0"])/100).astype(int); cj=np.floor((g["gy1"]-ym)/100).astype(int)
okc=(ci>=0)&(ci<nx)&(cj>=0)&(cj<ny); sh=np.full(len(a),np.nan,"float32"); sh[okc]=grid[cj[okc]*nx+ci[okc]]
print("edges",len(a),"with LST",np.isfinite(T50).mean(),"with shade",np.isfinite(sh).mean())
np.savez_compressed(PROC/"walk_graph.npz",x=X.astype("float32"),y=Y.astype("float32"),u=a.astype(np.int32),v=b.astype(np.int32),len=L.astype("float32"),T=T50,T90=T90,shade=sh,hw=hw.astype("U16"))
