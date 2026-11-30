"""Heat-aware pedestrian routing on the OSM walk network (Cairo).

Edge time        t_e   = len_e / 1.3 m/s
Heat excess      exc_e = max(0, T_e - 35 C),  T_e = mean summer-day LST p50 sampled at both ends + midpoint
Penalised cost   c_e(lam) = t_e * (1 + lam * exc_e / 10)         lam = 0 -> fastest route; lam up -> cooler, longer
Route exposure   X = sum_e t_e[min] * exc_e   (degC-minutes above 35 C)   [objective 2 of the bi-criteria problem]
Sweeping lam traces the (convex-hull part of the) Pareto front of {time, exposure}  (weighted-sum scalarisation).
"""
import json, numpy as np, pandas as pd, scipy.sparse as sp
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import cKDTree
from pathlib import Path
SPEED=1.3; T0=35.0
ROOT=Path(__file__).resolve().parents[1]; PROC=ROOT/"data/processed"

class Walk:
    def __init__(self,path=PROC/"walk_graph.npz"):
        z=np.load(path); self.x=z["x"].astype("float64"); self.y=z["y"].astype("float64")
        self.u=z["u"]; self.v=z["v"]; self.len=z["len"].astype("float64"); self.T=z["T"].astype("float64"); self.shade=z["shade"].astype("float64")
        self.T90=z["T90"].astype("float64")
        self.t=self.len/SPEED/60.0; self.exc=np.clip(self.T-T0,0,None)
        self.tree=cKDTree(np.c_[self.x,self.y]); self.N=len(self.x)
        self.key=np.minimum(self.u,self.v).astype(np.int64)*self.N+np.maximum(self.u,self.v)
        o=np.argsort(self.key); self._ks=self.key[o]; self._ko=o
    def snap(self,x,y): d,i=self.tree.query([x,y]); return int(i),float(d)
    def edge_id(self,a,b):
        k=min(a,b)*self.N+max(a,b); return self._ko[np.searchsorted(self._ks,k)]
    def route(self,src,dst,lam=0.0,buf=1500.0):
        """Shortest path under cost t*(1+lam*exc/10). Returns dict(nodes, edges, metrics)."""
        x0,x1=sorted([self.x[src],self.x[dst]]); y0,y1=sorted([self.y[src],self.y[dst]])
        d=np.hypot(self.x[src]-self.x[dst],self.y[src]-self.y[dst]); b=max(buf,0.8*d)
        ni=self.tree.query_ball_point([(x0+x1)/2,(y0+y1)/2],r=np.hypot(x1-x0,y1-y0)/2+b)
        m=np.zeros(self.N,bool); m[ni]=True; em=np.where(m[self.u]&m[self.v])[0]
        loc=np.full(self.N,-1,np.int64); loc[ni]=np.arange(len(ni))
        cost=self.t[em]*(1+lam*self.exc[em]/10.0)
        a=loc[self.u[em]]; bb=loc[self.v[em]]; n=len(ni)
        g=sp.csr_matrix((np.r_[cost,cost],(np.r_[a,bb],np.r_[bb,a])),shape=(n,n))
        dist,pred=dijkstra(g,directed=True,indices=loc[src],return_predecessors=True)
        if not np.isfinite(dist[loc[dst]]): return None
        path=[loc[dst]]
        while path[-1]!=loc[src]: path.append(pred[path[-1]])
        nodes=np.array(ni)[path[::-1]]
        eid=np.array([self.edge_id(nodes[i],nodes[i+1]) for i in range(len(nodes)-1)])
        return dict(nodes=nodes,edges=eid,**self.metrics(eid))
    def metrics(self,eid):
        t=self.t[eid]; T=self.T[eid]; ok=np.isfinite(T); w=np.where(ok,t,0); tt=w.sum()
        Tf=np.where(ok,T,0)
        return dict(length_m=float(self.len[eid].sum()),time_min=float(t.sum()),exposure=float(np.nansum(t*np.clip(T-T0,0,None))),
                    mean_lst=float((Tf*w).sum()/tt) if tt>0 else np.nan,min_gt45=float(w[T>45].sum()),min_gt40=float(w[T>40].sum()),min_gt50=float(w[T>50].sum()),
                    shade=float(np.nansum(self.shade[eid]*w)/tt) if tt>0 else np.nan)
    def coords(self,nodes): return np.c_[self.x[nodes],self.y[nodes]]
