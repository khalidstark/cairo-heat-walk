"""Cool-vs-fast route experiment, Pareto sweep, on two sets of origin-destination pairs:
 (a) REAL surveyed walking trips: Transport for Cairo OD survey 2021-2022 (WFS layer geonode:trip_lines, CC BY-NC 4.0, read from the
     sibling cairo-microbus-feeder repo), trips whose mode is exactly "walk", straight-line length 0.3-5 km, both ends within 150 m
     of the walk network. The survey gives origin and destination points only, so the path walked is not known: both routes are modelled.
 (b) SYNTHETIC sample (generated, not observed): 300 origins drawn with WorldPop weights, a random bearing and a random length of
     0.8-2.5 km. Kept for comparison with the first version of this repo."""
import sys, json, numpy as np, pandas as pd
sys.path.insert(0,str(__import__("pathlib").Path(__file__).resolve().parents[1]/"heat_layer"))
from walkmodel import Walk
from pyproj import Transformer
from common import *
W=Walk(); cells=pd.read_parquet(PROC/"heat_by_cell.parquet"); cells["pop"]=cells["pop"].fillna(0)
LAMS=[0,0.25,0.5,1,2,4,8,16]
def run(pairs,tag):
    """pairs: iterable of (id, ox, oy, dx, dy, od_m, district). Returns long table (one row per pair and lambda)."""
    rows=[]; skipped=0
    for k,(pid,ox,oy,dx,dy,dist,district) in enumerate(pairs):
        s,ds=W.snap(ox,oy); t,dt=W.snap(dx,dy)
        if ds>150 or dt>150 or s==t: skipped+=1; continue
        base=None
        for lam in LAMS:
            try: rt=W.route(s,t,lam)
            except Exception as e: rt=None
            if rt is None: break
            if base is None: base=rt
            rows.append(dict(pair=pid,lam=lam,od_m=dist,**{m:rt[m] for m in ["length_m","time_min","exposure","mean_lst","min_gt40","min_gt45","min_gt50","shade"]},base_time=base["time_min"],base_exposure=base["exposure"],district=district,ox=ox,oy=oy,dx=dx,dy=dy))
        if k%100==0: print(tag,k,len(rows),flush=True)
    df=pd.DataFrame(rows); df["detour_pct"]=100*(df.time_min/df.base_time-1); df["exp_red_pct"]=100*(1-df.exposure/df.base_exposure.replace(0,np.nan))
    df=df[df.groupby("pair").lam.transform("count")==len(LAMS)]            # keep pairs routed for every lambda
    return df,skipped
def recommend(df):
    """Cool route = lowest exposure among the lambda solutions with detour <= 25 %."""
    out=[]
    for p,g in df.groupby("pair"):
        ok=g[g.detour_pct<=25]; b=g[g.lam==0].iloc[0]; c=ok.loc[ok.exposure.idxmin()]
        out.append(dict(pair=p,base_time=b.time_min,cool_time=c.time_min,base_exp=b.exposure,cool_exp=c.exposure,base_gt45=b.min_gt45,cool_gt45=c.min_gt45,base_lst=b.mean_lst,cool_lst=c.mean_lst,base_shade=b.shade,cool_shade=c.shade,lam=c.lam,district=b.district,ox=b.ox,oy=b.oy,dx=b.dx,dy=b.dy,od_m=b.od_m,walk_m=b.length_m))
    return pd.DataFrame(out)
def summary(o):
    red=100*(1-o.cool_exp/o.base_exp.replace(0,np.nan))     # pairs with zero exposure on the fastest route have no reduction to compute
    return dict(pairs=int(len(o)),pairs_with_exposure=int((o.base_exp>0).sum()),detour_pct_mean=float((100*(o.cool_time/o.base_time-1)).mean()),exposure_reduction_pct_mean=float(red.mean()),exposure_reduction_pct_median=float(red.median()),
        exposure_reduction_pct_p90=float(red.quantile(.9)),exposure_reduction_pct_max=float(red.max()),
        min_gt45_fast=float(o.base_gt45.mean()),min_gt45_cool=float(o.cool_gt45.mean()),mean_lst_fast=float(o.base_lst.mean()),mean_lst_cool=float(o.cool_lst.mean()),
        pct_pairs_cooler=float((o.cool_exp<o.base_exp*0.95).mean()*100),n_pairs_cooler=int((o.cool_exp<o.base_exp*0.95).sum()),walk_time_fast_mean_min=float(o.base_time.mean()),walk_m_median=float(o.walk_m.median()))
# ---- (b) synthetic sample (same seeds as the first version)
rng=np.random.default_rng(42)
d=cells[(cells["pop"]>50)&(cells.builtup_frac>0.3)]; org=d.sample(300,weights="pop",random_state=1); syn=[]
for k,(i,r) in enumerate(org.iterrows()):
    dist=rng.uniform(800,2500); ang=rng.uniform(0,2*np.pi); syn.append((k,r.x,r.y,r.x+dist*np.cos(ang),r.y+dist*np.sin(ang),dist,r.district))
df,sk=run(syn,"synthetic"); df.to_parquet(PROC/"route_experiment.parquet")
agg=df.groupby("lam").agg(pairs=("pair","nunique"),detour_pct=("detour_pct","mean"),exp_red_pct=("exp_red_pct","mean"),exp_red_med=("exp_red_pct","median"),min_gt45=("min_gt45","mean"),time=("time_min","mean"),mean_lst=("mean_lst","mean"),shade=("shade","mean")).round(2)
agg.to_csv(ROOT/"outputs/route_pareto_by_lambda.csv"); print(agg)
o=recommend(df); o.drop(columns="walk_m").to_csv(ROOT/"outputs/cool_vs_fast_pairs.csv",index=False)
s=summary(o); s["sample"]="SYNTHETIC: 300 WorldPop-weighted random origins, random bearing, 0.8-2.5 km; generated, not observed trips"; s["skipped_not_on_network"]=int(sk)
# ---- (a) real surveyed walking trips
tfc=json.load(open(TFC/"trip_lines.json"))["features"]; tr=Transformer.from_crs(4326,EPSG,always_xy=True); real=[]; n_walk=0
gx=json.load(open(PROC/"grid100.json")); cid=pd.Series(cells.district.values,index=cells.cell_id.values)
for f in tfc:
    p=f["properties"]
    if p["mode"]!="walk": continue
    n_walk+=1; c=f["geometry"]["coordinates"]; ox,oy=tr.transform(*c[0][:2]); dx,dy=tr.transform(*c[-1][:2]); L=float(np.hypot(ox-dx,oy-dy))
    if not 300<=L<=5000: continue
    ci=int((ox-gx["gx0"])//100); cj=int((gx["gy1"]-oy)//100); dn=cid.get(cj*gx["nx"]+ci,None) if 0<=ci<gx["nx"] and 0<=cj<gx["ny"] else None
    real.append((p["fid"],ox,oy,dx,dy,L,dn))
dfr,skr=run(real,"tfc_walk"); dfr.to_parquet(PROC/"route_experiment_tfc_walk.parquet")
aggr=dfr.groupby("lam").agg(pairs=("pair","nunique"),detour_pct=("detour_pct","mean"),exp_red_pct=("exp_red_pct","mean"),exp_red_med=("exp_red_pct","median"),min_gt45=("min_gt45","mean"),time=("time_min","mean"),mean_lst=("mean_lst","mean"),shade=("shade","mean")).round(2)
aggr.to_csv(ROOT/"outputs/route_pareto_by_lambda_tfc_walk.csv"); print(aggr)
orl=recommend(dfr); orl.to_csv(ROOT/"outputs/cool_vs_fast_pairs_tfc_walk.csv",index=False)
sr=summary(orl); sr.update(sample="REAL origin-destination points: Transport for Cairo OD survey 2021-2022, mode == walk, straight-line 0.3-5 km; routes are modelled (the survey has no path)",
    survey_walk_trips=int(n_walk),in_length_range=int(len(real)),skipped_not_on_network_or_unroutable=int(len(real)-len(orl)))
s["tfc_walk_trips"]=sr
json.dump(s,open(ROOT/"outputs/cool_vs_fast_summary.json","w"),indent=1); print(json.dumps(s,indent=1))
