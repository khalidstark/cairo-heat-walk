"""Download cropped, reprojected (EPSG:32636, 30 m) Landsat scenes: LST (C), NDVI, NDBI, valid mask. Saved as npz per scene."""
import json, sys, numpy as np, rasterio, planetary_computer as pc, pystac_client
from rasterio.vrt import WarpedVRT
from rasterio.enums import Resampling
from concurrent.futures import ThreadPoolExecutor
from common import *
tf,W,H=grid(); print("grid",W,H)
cat=pystac_client.Client.open("https://planetarycomputer.microsoft.com/api/stac/v1",modifier=pc.sign_inplace)
items=json.load(open(RAW/"landsat_items.json"))
(RAW/"scenes").mkdir(exist_ok=True)
def rd(href,res=Resampling.nearest):
    with rasterio.open(href) as src:
        with WarpedVRT(src,crs=f"EPSG:{EPSG}",transform=tf,width=W,height=H,resampling=res,nodata=src.nodata) as v:
            return v.read(1)
def do(rec,season):
    f=RAW/"scenes"/f"{season}_{rec['id']}.npz"
    if f.exists(): return f.name,"cached"
    try:
        it=cat.get_collection("landsat-c2-l2").get_item(rec["id"]); it=pc.sign(it)
        st=rd(it.assets["lwir11"].href); qa=rd(it.assets["qa_pixel"].href)
        valid=(st>0)&((qa&0b111111)==0)   # fill, dilated cloud, cirrus, cloud, shadow, snow
        lst=np.where(valid,st*0.00341802+149.0-273.15,np.nan).astype("float32")
        if season=="summer":
            red=rd(it.assets["red"].href)*2.75e-5-0.2; nir=rd(it.assets["nir08"].href)*2.75e-5-0.2; sw=rd(it.assets["swir16"].href)*2.75e-5-0.2
            ndvi=((nir-red)/(nir+red+1e-6)).astype("float32"); ndbi=((sw-nir)/(sw+nir+1e-6)).astype("float32")
            ndvi[~valid]=np.nan; ndbi[~valid]=np.nan
        else: ndvi=ndbi=np.zeros(1,"float32")
        np.savez_compressed(f,lst=lst.astype("float16"),ndvi=ndvi.astype("float16"),ndbi=ndbi.astype("float16"),dt=rec["dt"],cc=rec["cc"])
        return f.name,f"ok valid={valid.mean():.2f} medLST={np.nanmedian(lst):.1f}"
    except Exception as e: return rec["id"],f"ERR {e}"
jobs=[]
for season in ("summer","winter"):
    for r in items[season]:
        if season=="summer" and r["dt"][:4]<"2021": continue
        jobs.append((r,season))
if len(sys.argv)>1: jobs=jobs[:int(sys.argv[1])]
print(len(jobs),"scenes")
with ThreadPoolExecutor(6) as ex:
    for k,(n,m) in enumerate(ex.map(lambda a:do(*a),jobs)): print(k,n,m,flush=True)
