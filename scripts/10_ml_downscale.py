"""Predict 100 m summer LST p50 from NDVI/NDBI/building density/height/shade/land cover with SPATIAL BLOCK cross-validation."""
import numpy as np, pandas as pd, json, lightgbm as lgb
from sklearn.model_selection import GroupKFold, KFold
from sklearn.linear_model import LinearRegression, RidgeCV
from sklearn.metrics import r2_score, mean_squared_error, mean_absolute_error
from common import *
df=pd.read_parquet(PROC/"heat_by_cell.parquet").dropna(subset=["lst_p50","ndvi","ndbi","bldg_density"]).copy()
feats=["ndvi","ndbi","bldg_density","bldg_height_m","shade_frac_15h","tree_frac","builtup_frac","water_frac","crop_frac","bare_frac","grass_frac"]
df[feats]=df[feats].fillna(0)
y=df.lst_p50.values; X=df[feats].values
BLK=3000  # 3 km blocks; also 6 km as stress test
res={}
def run(name,mk,cols,groups,k=5):
    pred=np.zeros(len(df)); cv=GroupKFold(k) if groups is not None else KFold(k,shuffle=True,random_state=0)
    for tr,te in cv.split(X,y,groups):
        m=mk(); m.fit(df[cols].values[tr],y[tr]); pred[te]=m.predict(df[cols].values[te])
    return dict(r2=r2_score(y,pred),rmse=mean_squared_error(y,pred)**.5,mae=mean_absolute_error(y,pred)),pred
for blk in (3000,6000):
    g=(df.x//blk).astype(int)*10000+(df.y//blk).astype(int)
    for nm,mk,cols in [("mean_baseline",lambda:LinearRegression(),[]),("linear_ndvi",lambda:LinearRegression(),["ndvi"]),("ridge_all",lambda:RidgeCV(alphas=[.1,1,10]),feats),
        ("lightgbm",lambda:lgb.LGBMRegressor(n_estimators=400,learning_rate=.05,num_leaves=31,min_child_samples=50,subsample=.8,subsample_freq=1,colsample_bytree=.8,verbose=-1,n_jobs=4),feats)]:
        if nm=="mean_baseline":
            pred=np.zeros(len(df))
            for tr,te in GroupKFold(5).split(X,y,g): pred[te]=y[tr].mean()
            r=dict(r2=r2_score(y,pred),rmse=mean_squared_error(y,pred)**.5,mae=mean_absolute_error(y,pred))
        else: r,pred=run(nm,mk,cols,g)
        res[f"spatial{blk//1000}km_{nm}"]=r; print(blk,nm,{k:round(v,3) for k,v in r.items()},flush=True)
        if nm=="lightgbm" and blk==3000: df["pred_cv"]=pred
r,_=run("lightgbm_random",lambda:lgb.LGBMRegressor(n_estimators=400,learning_rate=.05,num_leaves=31,min_child_samples=50,subsample=.8,subsample_freq=1,colsample_bytree=.8,verbose=-1,n_jobs=4),feats,None)
res["random_kfold_lightgbm"]=r; print("random-kfold (leaky) lightgbm",r)
# no-landcover variant to avoid WorldCover<->LST circularity
f2=["ndvi","ndbi","bldg_density","bldg_height_m","shade_frac_15h"]
g=(df.x//3000).astype(int)*10000+(df.y//3000).astype(int)
r,_=run("lgb_noLC",lambda:lgb.LGBMRegressor(n_estimators=400,learning_rate=.05,num_leaves=31,min_child_samples=50,verbose=-1,n_jobs=4),f2,g); res["spatial3km_lightgbm_no_landcover"]=r; print("no landcover",r)
# residual error by LCZ (spatial CV)
df["res"]=df.pred_cv-df.lst_p50
lz=df.dropna(subset=["lcz"]).groupby("lcz").res.agg(["count",lambda s:np.sqrt((s**2).mean()),"mean"]); lz.columns=["n","rmse","bias"]; lz.round(2).to_csv(ROOT/"outputs/ml_error_by_lcz.csv")
m=lgb.LGBMRegressor(n_estimators=400,learning_rate=.05,verbose=-1,n_jobs=4).fit(df[feats],y)
imp=dict(zip(feats,[int(v) for v in m.booster_.feature_importance("gain")])); res["feature_gain"]=imp
res["n_cells"]=len(df); res["target_sd_C"]=float(y.std())
json.dump(res,open(ROOT/"outputs/ml_cv_results.json","w"),indent=1)
df[["cell_id","pred_cv"]].to_parquet(PROC/"ml_pred_cv.parquet"); print(imp)
