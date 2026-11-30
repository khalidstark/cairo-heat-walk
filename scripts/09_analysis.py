"""Surface-heat-island analysis by district / LCZ / land cover + LST vs NASA POWER air temperature."""
import numpy as np, pandas as pd, json, glob
from common import *
OUT=ROOT/"outputs"; OUT.mkdir(exist_ok=True)
df=pd.read_parquet(PROC/"heat_by_cell.parquet")
df["pop"]=df["pop"].fillna(0)
df["shade_wc_15h"]=df.shade_total_15h; df["shade_total_15h"]=df.shade_total_15h_meta.fillna(df.shade_total_15h)   # shade15 below = building shade U Meta 1 m canopy
LCZ={1:"Compact high-rise",2:"Compact midrise",3:"Compact low-rise",4:"Open high-rise",5:"Open midrise",6:"Open low-rise",7:"Lightweight low-rise",8:"Large low-rise",9:"Sparsely built",10:"Heavy industry",11:"Dense trees",12:"Scattered trees",13:"Bush/scrub",14:"Low plants",15:"Bare rock/paved",16:"Bare soil/sand",17:"Water"}
def dom(r):
    d={"tree":r.tree_frac,"built-up":r.builtup_frac,"cropland":r.crop_frac,"bare/sparse":r.bare_frac,"grass/shrub":r.grass_frac,"water":r.water_frac}; return max(d,key=d.get)
df["landcover"]=df.apply(dom,axis=1)
# references: irrigated cropland (Nile valley/delta) and bare desert, cells >95% of class
ref_crop=df[df.crop_frac>0.95].lst_p50.median(); ref_bare=df[df.bare_frac>0.95].lst_p50.median()
print("ref cropland",ref_crop,"ref desert",ref_bare)
urban=df[df.builtup_frac>0.5]
def stat(g):
    w=g["pop"]
    pw=np.average(g.lst_p50,weights=w) if w.sum()>0 else np.nan
    return pd.Series(dict(cells=len(g),pop=w.sum(),lst_p50_mean=g.lst_p50.mean(),lst_p90_mean=g.lst_p90.mean(),lst_p50_popw=pw,
        pct_pop_gt45=100*w[g.lst_p50>45].sum()/w.sum() if w.sum()>0 else np.nan,ndvi=g.ndvi.mean(),bldg_density=g.bldg_density.mean(),shade15=g.shade_total_15h.mean(),canopy_meta=g.canopy_frac_meta.mean(),tree_wc=g.tree_frac.mean(),air15_era5l=g.air_t2m_era5l_15h.mean(),
        suhi_vs_crop=g.lst_p50.mean()-ref_crop,suhi_vs_desert=g.lst_p50.mean()-ref_bare,winter_p50=g.lst_winter_p50.mean(),summer_minus_winter=(g.lst_p50-g.lst_winter_p50).mean(),unc=g.lst_unc_c.mean()))
d=df[df.builtup_frac>0.3].groupby("district").apply(stat,include_groups=False); d=d[(d.cells>=100)&(d["pop"]>20000)].sort_values("lst_p50_popw",ascending=False)
d.round(2).to_csv(OUT/"district_stats.csv"); print(d[["cells","pop","lst_p50_mean","lst_p50_popw","pct_pop_gt45","suhi_vs_crop","suhi_vs_desert"]].round(1).head(12)); print(d[["pop","lst_p50_popw","pct_pop_gt45","suhi_vs_crop","suhi_vs_desert"]].round(1).tail(6))
lz=df.dropna(subset=["lcz"]).assign(lcz_name=lambda x:x.lcz.astype(int).map(LCZ)).groupby(["lcz","lcz_name"]).apply(stat,include_groups=False); lz=lz[lz.cells>=50]; lz.round(2).to_csv(OUT/"lcz_stats.csv"); print(lz[["cells","lst_p50_mean","suhi_vs_crop","suhi_vs_desert","ndvi","bldg_density"]].round(2))
lc=df.groupby("landcover").apply(stat,include_groups=False); lc.round(2).to_csv(OUT/"landcover_stats.csv"); print(lc[["cells","lst_p50_mean","ndvi"]].round(2))
# city-wide corr
cor=df[["lst_p50","ndvi","ndbi","bldg_density","bldg_height_m","tree_frac","canopy_frac_meta","shade_frac_15h","air_t2m_era5l_15h"]].corr(method="spearman").round(2); cor.to_csv(OUT/"lst_correlations.csv"); print(cor.lst_p50)
# air temperature relation: scene-level median LST (urban core) vs POWER T2M at overpass hour (UTC 08)
p=pd.read_parquet(PROC/"nasa_power_hourly_cairo_2021_2025.parquet")
sc=pd.read_csv(OUT/"summer_scene_dates.csv"); sc=sc[sc.core_cover>=0.8].copy()
sc["utc"]=pd.to_datetime(sc.date)+pd.Timedelta(hours=8)
sc=sc.merge(p[["T2M","WS10M"]],left_on="utc",right_index=True,how="left").dropna(subset=["T2M"])
dmax=p.T2M.resample("D").max(); sc["T2M_dailymax"]=sc.date.map(lambda d:dmax.get(pd.Timestamp(d)))
from scipy.stats import linregress
r=linregress(sc.T2M,sc.core_median_C); rm=linregress(sc.T2M_dailymax,sc.core_median_C)
summ=p[(p.index.month.isin([6,7,8,9]))&(p.index.hour==12)]  # 15:00 EEST/12 UTC
rel=dict(n_scenes=len(sc),slope_vs_T2M_overpass=r.slope,intercept=r.intercept,r2=r.rvalue**2,slope_vs_dailymax=rm.slope,r2_dailymax=rm.rvalue**2,
  mean_LST_minus_T2M_overpass=float((sc.core_median_C-sc.T2M).mean()),summer_T2M_12utc_mean=float(summ.T2M.mean()),summer_T2M_12utc_p90=float(summ.T2M.quantile(.9)),summer_T2M_12utc_max=float(summ.T2M.max()),
  summer_ghi_12utc_mean=float(p[(p.index.month.isin([6,7,8,9]))&(p.index.hour==10)].ALLSKY_SFC_SW_DWN.mean()))
json.dump(rel,open(OUT/"air_temp_relation.json","w"),indent=1); print(rel)
