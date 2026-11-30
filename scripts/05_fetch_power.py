"""NASA POWER hourly (T2M, WS10M, GHI) for Cairo point 2021-2025. Source: https://power.larc.nasa.gov (public domain / CC0-like, cite NASA POWER)."""
import requests, pandas as pd, io
from common import *
u="https://power.larc.nasa.gov/api/temporal/hourly/point"
fr=[]
for y in range(2021,2026):
    r=requests.get(u,params=dict(parameters="T2M,WS10M,ALLSKY_SFC_SW_DWN",community="RE",longitude=31.25,latitude=30.05,start=f"{y}0101",end=f"{y}1231",format="JSON",**{"time-standard":"UTC"}),timeout=180,headers={"User-Agent":"cairo-heat-walk hackathon research (GIW26)"})
    r.raise_for_status(); p=r.json()["properties"]["parameter"]
    d=pd.DataFrame(p); d.index=pd.to_datetime(d.index,format="%Y%m%d%H"); fr.append(d); print(y,len(d))
d=pd.concat(fr); d=d.replace(-999,float("nan")); d.index.name="utc"
d.to_parquet(PROC/"nasa_power_hourly_cairo_2021_2025.parquet"); print(d.describe())
