"""Cool-vs-fast route experiment on sampled origin-destination pairs (feeder walks 0.8-2.5 km), Pareto sweep."""
import sys, numpy as np, pandas as pd, json
sys.path.insert(0,str(__import__("pathlib").Path(__file__).resolve().parents[1]/"heat_layer"))
from walkmodel import Walk
from common import *
W=Walk(); cells=pd.read_parquet(PROC/"heat_by_cell.parquet"); cells["pop"]=cells["pop"].fillna(0)
rng=np.random.default_rng(42)
d=cells[(cells["pop"]>50)&(cells.builtup_frac>0.3)]
org=d.sample(300,weights="pop",random_state=1)
LAMS=[0,0.25,0.5,1,2,4,8,16]; rows=[]
for k,(i,r) in enumerate(org.iterrows()):
    dist=rng.uniform(800,2500); ang=rng.uniform(0,2*np.pi)
    dx,dy=r.x+dist*np.cos(ang),r.y+dist*np.sin(ang)
    s,ds=W.snap(r.x,r.y); t,dt=W.snap(dx,dy)
    if ds>150 or dt>150 or s==t: continue
    base=None
    for lam in LAMS:
        try: rt=W.route(s,t,lam)
        except Exception as e: rt=None
        if rt is None: break
        if base is None: base=rt
        rows.append(dict(pair=k,lam=lam,od_m=dist,**{m:rt[m] for m in ["length_m","time_min","exposure","mean_lst","min_gt40","min_gt45","min_gt50","shade"]},base_time=base["time_min"],base_exposure=base["exposure"],district=r.district,ox=r.x,oy=r.y,dx=dx,dy=dy))
    if k%50==0: print(k,len(rows),flush=True)
df=pd.DataFrame(rows); df["detour_pct"]=100*(df.time_min/df.base_time-1); df["exp_red_pct"]=100*(1-df.exposure/df.base_exposure.replace(0,np.nan))
df.to_parquet(PROC/"route_experiment.parquet")
agg=df.groupby("lam").agg(pairs=("pair","nunique"),detour_pct=("detour_pct","mean"),exp_red_pct=("exp_red_pct","mean"),exp_red_med=("exp_red_pct","median"),min_gt45=("min_gt45","mean"),time=("time_min","mean"),mean_lst=("mean_lst","mean"),shade=("shade","mean")).round(2)
agg.to_csv(ROOT/"outputs/route_pareto_by_lambda.csv"); print(agg)
# recommended cool route: lowest exposure among lambda solutions with detour <= 25 %
out=[]
for p,g in df.groupby("pair"):
    ok=g[g.detour_pct<=25]; b=g[g.lam==0].iloc[0]; c=ok.loc[ok.exposure.idxmin()]
    out.append(dict(pair=p,base_time=b.time_min,cool_time=c.time_min,base_exp=b.exposure,cool_exp=c.exposure,base_gt45=b.min_gt45,cool_gt45=c.min_gt45,base_lst=b.mean_lst,cool_lst=c.mean_lst,base_shade=b.shade,cool_shade=c.shade,lam=c.lam,district=b.district,ox=b.ox,oy=b.oy,dx=b.dx,dy=b.dy,od_m=b.od_m))
o=pd.DataFrame(out); o.to_csv(ROOT/"outputs/cool_vs_fast_pairs.csv",index=False)
s=dict(pairs=len(o),detour_pct_mean=float((100*(o.cool_time/o.base_time-1)).mean()),exposure_reduction_pct_mean=float((100*(1-o.cool_exp/o.base_exp)).mean()),exposure_reduction_pct_median=float((100*(1-o.cool_exp/o.base_exp)).median()),
  min_gt45_fast=float(o.base_gt45.mean()),min_gt45_cool=float(o.cool_gt45.mean()),mean_lst_fast=float(o.base_lst.mean()),mean_lst_cool=float(o.cool_lst.mean()),pct_pairs_cooler=float((o.cool_exp<o.base_exp*0.95).mean()*100))
json.dump(s,open(ROOT/"outputs/cool_vs_fast_summary.json","w"),indent=1); print(s); print(((1-o.cool_exp/o.base_exp)*100).describe(percentiles=[.5,.75,.9,.95,.99]))
