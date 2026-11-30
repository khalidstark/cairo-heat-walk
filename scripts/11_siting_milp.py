"""Shade/tree/e-bike hub siting: heat-weighted maximum coverage MILP (PuLP + HiGHS) vs baselines."""
import numpy as np, pandas as pd, pulp, json, time
from scipy.spatial import cKDTree
from common import *
df=pd.read_parquet(PROC/"heat_by_cell.parquet"); df["pop"]=df["pop"].fillna(0)
R=400.0   # catchment radius (m) ~ 5-min walk at 1.3 m/s; Euclid proxy for network distance (OSM walk network detour factor ~1.3 not applied)
d=df[(df["pop"]>=20)&(df.builtup_frac>0.15)&np.isfinite(df.lst_p90)].copy()
d["heat_w"]=np.clip(d.lst_p50-35,0,None)/10.0       # heat excess, 10 degC units (p50 summer LST above 35 C)
d["w_exposed"]=d["pop"]*d.heat_w                    # heat-exposed walkers
d["w_exposed"]=d.w_exposed*(1-0.5*d.shade_total_15h.fillna(0))   # already-shaded cells need less
print(len(d),"demand cells; pop",d["pop"].sum(),"exposed-weight",d.w_exposed.sum())
xy=d[["x","y"]].values
# candidates: demand cells subsampled on a 200 m lattice (every cell whose index parity is 0) -> keeps MILP tractable
cand=d[((d.x//100).astype(int)%2==0)&((d.y//100).astype(int)%2==0)].reset_index(drop=True); cxy=cand[["x","y"]].values
tree=cKDTree(xy); cover=tree.query_ball_point(cxy,r=R)       # candidate -> demand idx
w=d.w_exposed.values; popw=d["pop"].values
print(len(cand),"candidates; nnz",sum(len(c) for c in cover))
def covered_value(sel,wt):
    s=set(); [s.update(cover[j]) for j in sel]; return float(wt[list(s)].sum()) if s else 0.0
def milp(k,wt,tl=300):
    m=pulp.LpProblem("mc",pulp.LpMaximize); xv=[pulp.LpVariable(f"x{j}",cat="Binary") for j in range(len(cand))]
    inv=[[] for _ in range(len(d))]
    for j,c in enumerate(cover):
        for i in c: inv[i].append(j)
    yv={i:pulp.LpVariable(f"y{i}",0,1) for i in range(len(d)) if inv[i] and wt[i]>0}
    m+=pulp.lpSum(wt[i]*yv[i] for i in yv); m+=pulp.lpSum(xv)<=k
    for i in yv: m+=yv[i]<=pulp.lpSum(xv[j] for j in inv[i])
    t=time.time(); m.solve(pulp.HiGHS(msg=False,timeLimit=tl,gapRel=0.005)); 
    sel=[j for j in range(len(cand)) if xv[j].value()>0.5]; 
    return sel,time.time()-t,pulp.value(m.objective),pulp.LpStatus[m.status]
def greedy(k,wt):
    cov=np.zeros(len(d),bool); sel=[]
    gain=np.array([wt[c].sum() for c in cover])
    for _ in range(k):
        j=int(np.argmax(gain)); sel.append(j); newly=[i for i in cover[j] if not cov[i]]; cov[newly]=True
        for i in newly:
            pass
        # recompute gains lazily for neighbours
        gain=np.array([wt[[i for i in c if not cov[i]]].sum() if len(c) else 0 for c in cover]) if _<k-1 else gain
    return sel
rng=np.random.default_rng(0); rows=[]; picks={}
tot=w.sum(); totpop=popw.sum()
for k in (25,50,100,200):
    sel,tm,obj,st=milp(k,w); picks[k]=sel
    sel_pop,_,_,_=milp(k,popw)
    g=greedy(k,w)
    top=list(np.argsort(-np.array([w[c].sum() for c in cover]))[:k])
    rnd=[covered_value(rng.choice(len(cand),k,replace=False),w) for _ in range(30)]
    r=dict(k=k,milp_exposed=covered_value(sel,w)/tot,greedy_exposed=covered_value(g,w)/tot,pop_milp_exposed=covered_value(sel_pop,w)/tot,topscore_exposed=covered_value(top,w)/tot,random_exposed=np.mean(rnd)/tot,
           milp_pop_cov=covered_value(sel,popw)/totpop,milp_status=st,solve_s=round(tm,1)); rows.append(r); print(r,flush=True)
res=pd.DataFrame(rows); res.to_csv(ROOT/"outputs/siting_results.csv",index=False)
k=100; c=cand.iloc[picks[k]].copy(); c["covered_w"]=[w[cover[j]].sum() for j in picks[k]]; c["covered_pop"]=[popw[cover[j]].sum() for j in picks[k]]
c["rank"]=c.covered_w.rank(ascending=False).astype(int)
c[["x","y","district","lst_p50","lst_p90","ndvi","shade_total_15h","covered_pop","covered_w","rank"]].sort_values("rank").to_csv(ROOT/"outputs/hub_priority_k100.csv",index=False)
json.dump(dict(radius_m=R,n_demand=len(d),n_cand=len(cand)),open(ROOT/"outputs/siting_meta.json","w"))
