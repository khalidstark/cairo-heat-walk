"""WorldPop crop, ESA WorldCover 2021, Sentinel-2 L2A summer-2024 NDVI/NDBI median, all on the 30 m UTM36N grid."""
import numpy as np, rasterio, collections, planetary_computer as pc, pystac_client, sys
from rasterio.vrt import WarpedVRT
from rasterio.enums import Resampling
from rasterio.windows import from_bounds
from concurrent.futures import ThreadPoolExecutor
from common import *
tf,W,H=grid()
cat=pystac_client.Client.open("https://planetarycomputer.microsoft.com/api/stac/v1",modifier=pc.sign_inplace)
prof=dict(driver="GTiff",height=H,width=W,count=1,dtype="float32",crs=f"EPSG:{EPSG}",transform=tf,compress="deflate",nodata=np.nan,tiled=True)
def rd(href,res,band=1,dst_nodata=None):
    with rasterio.open(href) as src:
        with WarpedVRT(src,crs=f"EPSG:{EPSG}",transform=tf,width=W,height=H,resampling=res,nodata=src.nodata) as v: return v.read(band)
which=sys.argv[1:] or ["wp","wc","s2"]
if "wp" in which:
    src=SHARED.parent/"cairo-hospital-ev-hubs/data/raw/worldpop/egy_ppp_2020.tif"
    # population is a count/pixel: reproject with sum-preserving approach: resample 'sum' to 30 m not supported -> keep native 100 m EPSG:4326 crop for later 100 m aggregation
    import shutil
    with rasterio.open(src) as s:
        w=from_bounds(*BBOX_LL,s.transform); a=s.read(1,window=w); p=s.profile; p.update(height=a.shape[0],width=a.shape[1],transform=s.window_transform(w),compress="deflate")
        with rasterio.open(RAW/"worldpop_egy_ppp_2020_cairo.tif","w",**p) as d: d.write(a,1)
    print("worldpop",a.shape,np.nansum(a[a>0]))
if "wc" in which:
    it=list(cat.search(collections=["esa-worldcover"],bbox=BBOX_LL,datetime="2021-01-01/2021-12-31").items()); print(len(it),"wc tiles")
    out=np.zeros((H,W),"uint8")
    for i in it:
        a=rd(i.assets["map"].href,Resampling.nearest); out=np.where(a>0,a,out)
    p=dict(prof,dtype="uint8",nodata=0); 
    with rasterio.open(PROC/"worldcover_30m.tif","w",**p) as d: d.write(out,1)
    print(np.unique(out,return_counts=True))
if "s2" in which:
    s=cat.search(collections=["sentinel-2-l2a"],bbox=BBOX_LL,datetime="2024-06-15/2024-09-15",query={"eo:cloud_cover":{"lt":3}})
    its=list(s.items()); byt=collections.defaultdict(list)
    for i in its: byt[i.properties["s2:mgrs_tile"]].append(i)
    sel=[]
    for t,l in byt.items(): sel+=sorted(l,key=lambda i:i.properties["eo:cloud_cover"])[:5]
    print(len(its),"s2 found; using",len(sel),{t:len(l) for t,l in byt.items()})
    def one(i):
        try:
            i=pc.sign(i); scl=rd(i.assets["SCL"].href,Resampling.nearest)
            b4=rd(i.assets["B04"].href,Resampling.average).astype("float32"); b8=rd(i.assets["B08"].href,Resampling.average).astype("float32"); b11=rd(i.assets["B11"].href,Resampling.average).astype("float32")
            ok=np.isin(scl,[4,5,6])&(b4>0)&(b8>0)&(b11>0)
            nd=(b8-b4)/(b8+b4+1e-6); nb=(b11-b8)/(b11+b8+1e-6)
            return np.where(ok,nd,np.nan).astype("float32"),np.where(ok,nb,np.nan).astype("float32")
        except Exception as e: print("ERR",i.id,e); return None
    with ThreadPoolExecutor(4) as ex: res=[r for r in ex.map(one,sel) if r]
    nd=np.nanmedian(np.stack([r[0] for r in res]),0); nb=np.nanmedian(np.stack([r[1] for r in res]),0)
    for n,a in (("s2_ndvi_summer2024_30m",nd),("s2_ndbi_summer2024_30m",nb)):
        with rasterio.open(PROC/f"{n}.tif","w",**prof) as d: d.write(a.astype("float32"),1)
    print("s2 ok",np.nanmean(nd),np.nanmean(nb))
