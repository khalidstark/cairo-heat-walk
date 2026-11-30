"""Real 2 m AIR temperature to sit next to the Landsat SURFACE temperature (it never replaces or relabels it).

(1) Measured: NOAA Integrated Surface Database (ISD, global-hourly), station 623660-99999 CAIRO INTERNATIONAL (HECA),
    30.1219 N 31.4056 E, 116 m. Hourly SYNOP/METAR air temperature 2021-2025. Public, no login:
    https://noaa-global-hourly-pds.s3.amazonaws.com/<year>/62366099999.csv  (NOAA open data, public domain).
(2) Gridded reanalysis: ERA5-Land hourly 2 m temperature (ECMWF/Copernicus, 0.1 deg, about 9-11 km) through the Open-Meteo
    archive API (no key): https://archive-api.open-meteo.com/v1/archive?models=era5_land . Summer months Jun-Sep 2021-2025,
    96 grid points over the bbox. It is a model reanalysis, not a measurement, and one value covers about 100 km2:
    it cannot show street-level or district-level contrasts.
Outputs:
  data/processed/isd_heca_hourly_2021_2025.parquet     hourly station air temperature (UTC)
  data/processed/air_temp_era5land_points.csv          per grid point summer means (overpass hour, 15:00 local, daily max, daily min)
  outputs/air_temp_station_vs_lst.csv                  per clear Landsat date: core median LST, station, ERA5-Land and POWER air temperature
  outputs/air_temp_relation.json                       regressions and summer statistics for all three air-temperature sources
"""
import json, time, glob, numpy as np, pandas as pd, requests, certifi
from scipy.stats import linregress
from common import *
OUT=ROOT/"outputs"; ISD=RAW/"isd"; E5=RAW/"era5land"; ISD.mkdir(exist_ok=True); E5.mkdir(exist_ok=True)
YEARS=range(2021,2026); UA={"User-Agent":"heat-walk hackathon research"}
# ---------------- (1) station
fr=[]
for y in YEARS:
    f=ISD/f"heca_{y}.csv"
    if not f.exists():
        r=requests.get(f"https://noaa-global-hourly-pds.s3.amazonaws.com/{y}/62366099999.csv",timeout=180,verify=certifi.where(),headers=UA); r.raise_for_status(); f.write_bytes(r.content)
    d=pd.read_csv(f,usecols=["DATE","REPORT_TYPE","TMP"],dtype=str)
    t=d.TMP.str.split(",",expand=True); d["t"]=pd.to_numeric(t[0],errors="coerce")/10.0; d["q"]=t[1]
    d=d[(t[0]!="+9999")&d.q.isin(["1","5"])]          # ISD quality codes: 1 = passed all checks, 5 = passed (NCEI data source)
    d["utc"]=pd.to_datetime(d.DATE).dt.round("h"); fr.append(d[["utc","t"]])
st=pd.concat(fr).groupby("utc").t.mean().rename("t_air_heca").to_frame(); st=st[(st.t_air_heca>-5)&(st.t_air_heca<55)]
st.to_parquet(PROC/"isd_heca_hourly_2021_2025.parquet"); print("station hours",len(st),st.index.min(),st.index.max())
# ---------------- (2) ERA5-Land grid, summer only
lons=np.round(np.arange(30.8,31.9+1e-9,0.1),1); lats=np.round(np.arange(29.7,30.4+1e-9,0.1),1)
pts=[(la,lo) for la in lats for lo in lons]; rows=[]; series={}
for y in YEARS:
    for k in range(0,len(pts),12):
        f=E5/f"era5land_{y}_{k:03d}.json"
        if not f.exists():
            chunk=pts[k:k+12]
            for attempt in range(6):
                r=requests.get("https://archive-api.open-meteo.com/v1/archive",params=dict(latitude=",".join(str(p[0]) for p in chunk),longitude=",".join(str(p[1]) for p in chunk),
                    start_date=f"{y}-06-01",end_date=f"{y}-09-30",hourly="temperature_2m",models="era5_land",timezone="GMT"),timeout=120,verify=certifi.where(),headers=UA)
                if r.status_code==200: break
                print("retry",y,k,r.status_code,flush=True); time.sleep(20*(attempt+1))
            r.raise_for_status(); f.write_text(r.text); time.sleep(4)
        js=json.loads(f.read_text()); js=js if isinstance(js,list) else [js]
        for (la,lo),j in zip(pts[k:k+12],js):
            s=pd.Series(j["hourly"]["temperature_2m"],index=pd.to_datetime(j["hourly"]["time"]),dtype="float64")
            series.setdefault((la,lo),[]).append(s); series[(la,lo,"grid")]=(j["latitude"],j["longitude"])
    print("era5-land",y,flush=True)
for la,lo in pts:
    s=pd.concat(series[(la,lo)]); gl=series[(la,lo,"grid")]; dly=s.resample("D")
    rows.append(dict(lat=la,lon=lo,grid_lat=gl[0],grid_lon=gl[1],n_hours=int(s.notna().sum()),
        t2m_overpass_mean=float(s[s.index.hour.isin([8,9])].mean()),      # Landsat overpass about 08:20-08:30 UTC
        t2m_15h_mean=float(s[s.index.hour==12].mean()),                    # 15:00 local (EEST = UTC+3)
        t2m_dailymax_mean=float(dly.max().mean()),t2m_dailymax_p90=float(dly.max().quantile(.9)),t2m_dailymin_mean=float(dly.min().mean())))
E=pd.DataFrame(rows); E.to_csv(PROC/"air_temp_era5land_points.csv",index=False); print(E.describe().round(2))
# ---------------- relations with Landsat scenes (urban-core box of 06_composite: x 320-350 km, y 3318-3340 km UTM 36N)
from pyproj import Transformer
tr=Transformer.from_crs(4326,EPSG,always_xy=True); ex,ey=tr.transform(E.lon.values,E.lat.values)
incore=(ex>320000)&(ex<350000)&(ey>3318000)&(ey<3340000); core_pts=[p for p,m in zip(pts,incore) if m]; print("ERA5-Land points in core box",core_pts)
e5core=pd.concat([pd.concat(series[p]) for p in core_pts],axis=1).mean(axis=1)
p=pd.read_parquet(PROC/"nasa_power_hourly_cairo_2021_2025.parquet")
sc=pd.read_csv(OUT/"summer_scene_dates.csv"); sc=sc[sc.core_cover>=0.8].copy(); sc["date"]=pd.to_datetime(sc.date)
def at(series_,d,hours): v=[series_.get(d+pd.Timedelta(hours=h),np.nan) for h in hours]; return float(np.nanmean(v)) if np.isfinite(v).any() else np.nan
sc["t_air_heca_overpass"]=[at(st.t_air_heca,d,(8,9)) for d in sc.date]
sc["t_air_era5land_overpass"]=[at(e5core,d,(8,9)) for d in sc.date]
sc["t_air_power_overpass"]=[at(p.T2M,d,(8,)) for d in sc.date]
dmax=st.t_air_heca.resample("D").max(); sc["t_air_heca_dailymax"]=sc.date.map(dmax)
sc.round(3).to_csv(OUT/"air_temp_station_vs_lst.csv",index=False)
def reg(col):
    d=sc.dropna(subset=[col]); r=linregress(d[col],d.core_median_C)
    return dict(n_scenes=int(len(d)),slope=float(r.slope),intercept=float(r.intercept),r2=float(r.rvalue**2),mean_LST_minus_air=float((d.core_median_C-d[col]).mean()),
                min_LST_minus_air=float((d.core_median_C-d[col]).min()),max_LST_minus_air=float((d.core_median_C-d[col]).max()))
summer=lambda s: s[s.index.month.isin([6,7,8,9])]
def summ(s):
    s=summer(s).dropna(); d=s.resample("D").max().dropna()
    return dict(n_hours=int(len(s)),overpass_08_09utc_mean=float(s[s.index.hour.isin([8,9])].mean()),h15_local_12utc_mean=float(s[s.index.hour==12].mean()),h15_local_12utc_p90=float(s[s.index.hour==12].quantile(.9)),
                dailymax_mean=float(d.mean()),dailymax_p90=float(d.quantile(.9)),dailymax_max=float(d.max()),days_dailymax_ge40=float((d>=40).mean()*100))
old=json.load(open(OUT/"air_temp_relation.json")); old={k:v for k,v in old.items() if not isinstance(v,dict) and k!="note"}   # keep the flat NASA POWER keys written by 09_analysis.py
rel=dict(old,note="Flat keys are the NASA POWER (MERRA-2 reanalysis, about 50 km) relation from 09_analysis.py. Blocks below add a measured station and ERA5-Land. LST is surface temperature; none of these is derived from it.",
    station_heca=dict(source="NOAA ISD global-hourly 623660-99999 CAIRO INTERNATIONAL, measured 2 m air temperature",lat=30.121944,lon=31.405556,elev_m=116.43,
        lst_vs_air_at_overpass=reg("t_air_heca_overpass"),lst_vs_air_dailymax=reg("t_air_heca_dailymax"),summer_2021_2025=summ(st.t_air_heca)),
    era5_land=dict(source="ERA5-Land hourly 2 m temperature via Open-Meteo archive API, 0.1 deg reanalysis",core_points=[list(p_) for p_ in core_pts],
        lst_vs_air_at_overpass=reg("t_air_era5land_overpass"),summer_2021_2025_core=summ(e5core),
        bbox_points=int(len(E)),bbox_overpass_mean_range=[float(E.t2m_overpass_mean.min()),float(E.t2m_overpass_mean.max())],bbox_15h_mean_range=[float(E.t2m_15h_mean.min()),float(E.t2m_15h_mean.max())],
        bbox_dailymax_mean_range=[float(E.t2m_dailymax_mean.min()),float(E.t2m_dailymax_mean.max())]),
    nasa_power=dict(source="NASA POWER hourly T2M (MERRA-2 reanalysis) at 31.25E 30.05N",lst_vs_air_at_overpass=reg("t_air_power_overpass"),summer_2021_2025=summ(p.T2M)))
json.dump(rel,open(OUT/"air_temp_relation.json","w"),indent=1); print(json.dumps({k:v for k,v in rel.items() if isinstance(v,dict)},indent=1))
