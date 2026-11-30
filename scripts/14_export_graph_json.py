"""Contract degree-2 chains of the walk graph (additive attributes -> exact for the linear cost) and export web/data/graph.bin.gz,
plus districts.json and hotspots.json."""
import numpy as np, pandas as pd, gzip, json, geopandas as gpd
from collections import defaultdict
from pyproj import Transformer
from common import *
WEB=ROOT/"web/data"; WEB.mkdir(parents=True,exist_ok=True)
z=np.load(PROC/"walk_graph.npz"); X=z["x"].astype("float64"); Y=z["y"].astype("float64"); a=z["u"]; b=z["v"]; L=z["len"].astype("float64"); T=z["T"].astype("float64"); SH=z["shade"].astype("float64")
# optional bbox for the web graph (Greater Cairo urban core). Set from env or default whole walk graph
BB=None
tr=Transformer.from_crs(EPSG,4326,always_xy=True)
ok=np.isfinite(T)       # edges outside LST coverage cannot be scored
T=np.where(np.isfinite(T),T,np.nanmedian(T)); SH=np.where(np.isfinite(SH),SH,0)
exc=np.clip(T-35,0,None); 
def attrs(sel):
    l=L[sel]; return np.c_[l,l*exc[sel],l*T[sel],l*(T[sel]>45),l*SH[sel],l*np.clip(T[sel]-2-35,0,None),l*np.clip(T[sel]+2-35,0,None)]
A=attrs(np.arange(len(a)))
# keep only edges in the core urban bbox to bound web size: pop-bearing region
cells=pd.read_parquet(PROC/"heat_by_cell.parquet"); core=cells[cells["pop"].fillna(0)>200]
cx0,cx1,cy0,cy1=core.x.quantile(.005),core.x.quantile(.995),core.y.quantile(.005),core.y.quantile(.995)
print("core bbox utm",cx0,cx1,cy0,cy1)
keep=(X[a]>=cx0)&(X[a]<=cx1)&(Y[a]>=cy0)&(Y[a]<=cy1)&(X[b]>=cx0)&(X[b]<=cx1)&(Y[b]>=cy0)&(Y[b]<=cy1)
a=a[keep]; b=b[keep]; A=A[keep]; print("edges in core",len(a))
# largest connected component
import scipy.sparse as sp
from scipy.sparse.csgraph import connected_components
N=len(X); g=sp.csr_matrix((np.ones(len(a)),(a,b)),shape=(N,N)); nc,lab=connected_components(g,directed=False); big=np.bincount(lab[np.unique(np.r_[a,b])]).argmax()
m=lab[a]==big; a=a[m]; b=b[m]; A=A[m]; print("edges in LCC",len(a))
deg=np.bincount(np.r_[a,b],minlength=N)
adj=defaultdict(list)
for i,(u,v) in enumerate(zip(a,b)): adj[u].append((v,i)); adj[v].append((u,i))
visited=np.zeros(len(a),bool); out=[]
def walk(start,e0,first):
    tot=A[e0].copy(); visited[e0]=True; prev=start; cur=first
    while deg[cur]==2:
        nxt=[(w,e) for w,e in adj[cur] if not visited[e]]
        if not nxt: break
        w,e=nxt[0]; tot+=A[e]; visited[e]=True; prev=cur; cur=w
    return cur,tot
for s in np.where(deg!=2)[0]:
    if s not in adj: continue
    for w,e in adj[s]:
        if visited[e]: continue
        t,tot=walk(s,e,w); out.append((s,t,*tot))
# pure cycles skipped
E=np.array(out); eu=E[:,0].astype(np.int64); ev=E[:,1].astype(np.int64)
keepn=eu!=ev; E=E[keepn]; eu=eu[keepn]; ev=ev[keepn]
# dedupe parallel
d=pd.DataFrame(E); d["a"]=np.minimum(eu,ev); d["b"]=np.maximum(eu,ev); d=d.sort_values(2).drop_duplicates(["a","b"])
used=np.unique(np.r_[d.a,d.b]); remap=-np.ones(N,np.int64); remap[used]=np.arange(len(used))
lon,lat=tr.transform(X[used],Y[used]); n=len(used); m=len(d)
print("contracted nodes",n,"edges",m)
arr=[lon.astype("f4"),lat.astype("f4"),remap[d.a.values].astype("i4"),remap[d.b.values].astype("i4")]+[d[i].values.astype("f4") for i in (2,3,4,5,6,7,8)]
with gzip.open(WEB/"graph.bin.gz","wb",compresslevel=9) as f:
    for x in arr: f.write(x.tobytes())
json.dump(dict(n=n,m=m,note="nodes lon,lat f32; u,v i32; len,exc(len*excess35),lenT,len45,shade,excLo,excHi f32"),open(WEB/"graph.json","w"))
import os; print("graph.bin.gz MB",os.path.getsize(WEB/"graph.bin.gz")/1e6)
# districts
ds=pd.read_csv(ROOT/"outputs/district_stats.csv"); adm=gpd.read_file(RAW/"adm2.geojson")
adm["name"]=adm.shapeName; adm=adm.merge(ds.rename(columns={"district":"name"}),on="name",how="inner")
adm=adm.dissolve("name",aggfunc="first").reset_index() if adm.name.duplicated().any() else adm
adm["geometry"]=adm.geometry.simplify(0.0005)
adm[["name","pop","lst_p50_popw","lst_p50_mean","pct_pop_gt45","suhi_vs_crop","geometry"]].round(3).to_file(WEB/"districts.json",driver="GeoJSON")
hp=pd.read_csv(ROOT/"outputs/hub_priority_k100.csv"); lo,la=tr.transform(hp.x.values,hp.y.values)
hp["lon"]=lo; hp["lat"]=la; hp["pop"]=hp.covered_pop
hp[["rank","lon","lat","district","lst_p50","pop"]].sort_values("rank").round(5).to_json(WEB/"hotspots.json",orient="records")
