"""Tree canopy from the Meta / WRI Global Canopy Height map (Tolan et al. 2024, 1 m, Maxar imagery 2009-2020, model output, CC BY 4.0).
Source: s3://dataforgood-fb-data/forests/v1/alsgedi_global_v6_float/chm/<quadkey>.tif (public, no login), six zoom-9 tiles over the bbox.
The tiles are 65536 x 65536 uint8 (canopy height in whole metres), one TIFF strip per row and no overviews. To stay far below the
download limit we read every STEP-th row (default 4) at full column resolution by HTTP range request: a systematic 1-in-4 sample,
about 150 height samples per 30 m pixel. Nothing is stored except the 30 m aggregate:
  band 1 canopy_frac_ge3m : share of samples with canopy height >= 3 m
  band 2 canopy_frac_ge5m : share >= 5 m
  band 3 canopy_h_mean_m  : mean height of the samples >= 3 m (NaN where none)
  band 4 n_samples
"""
import sys, math, time, threading, numpy as np, rasterio
from rasterio.windows import Window
from concurrent.futures import ThreadPoolExecutor
from pyproj import Transformer
from common import *
STEP=int(sys.argv[1]) if len(sys.argv)>1 else 4
tf,W,H=grid(); X0,Y1=tf.c,tf.f
URL="/vsicurl/https://dataforgood-fb-data.s3.amazonaws.com/forests/v1/alsgedi_global_v6_float/chm/{}.tif"
def quadkeys(z=9):
    ks=set()
    for lon in np.arange(BBOX_LL[0],BBOX_LL[2]+1e-9,0.05):
        for lat in np.arange(BBOX_LL[1],BBOX_LL[3]+1e-9,0.05):
            x=int((lon+180)/360*2**z); y=int((1-math.asinh(math.tan(math.radians(lat)))/math.pi)/2*2**z); s=""
            for i in range(z,0,-1):
                m=1<<(i-1); s+=str((1 if x&m else 0)+(2 if y&m else 0))
            ks.add(s)
    return sorted(ks)
to3857=Transformer.from_crs(4326,3857,always_xy=True); toutm=Transformer.from_crs(3857,EPSG,always_xy=True)
bx0,by0=to3857.transform(BBOX_LL[0],BBOX_LL[1]); bx1,by1=to3857.transform(BBOX_LL[2],BBOX_LL[3])
n=np.zeros(H*W,np.int32); n3=np.zeros(H*W,np.int32); n5=np.zeros(H*W,np.int32); hs=np.zeros(H*W,np.float64)
lock=threading.Lock(); tl=threading.local()
env=rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",CPL_VSIL_CURL_CACHE_SIZE=400_000_000,GDAL_HTTP_MAX_RETRY=5,GDAL_HTTP_RETRY_DELAY=2,CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif")
env.__enter__()
for qk in quadkeys():
    with rasterio.open(URL.format(qk)) as s:
        t=s.transform; px=t.a
        c0=max(0,int((bx0-t.c)/px)); c1=min(s.width,int(math.ceil((bx1-t.c)/px)))
        r0=max(0,int((t.f-by1)/px)); r1=min(s.height,int(math.ceil((t.f-by0)/px)))
    if c1<=c0 or r1<=r0: continue
    rows=list(range(r0,r1,STEP)); xm=t.c+(np.arange(c0,c1)+.5)*px; knots=np.linspace(0,len(xm)-1,65).astype(int)
    print(qk,"rows",len(rows),"cols",c1-c0,flush=True)
    def one(r,qk=qk,t=t,xm=xm,knots=knots,c0=c0,c1=c1):
        for attempt in range(8):                                      # range reads fail now and then: reopen and retry
            try:
                if getattr(tl,"qk",None)!=qk:
                    tl.ds=rasterio.open(URL.format(qk)); tl.qk=qk
                a=tl.ds.read(1,window=Window(c0,r,c1-c0,1))[0]; break
            except Exception as e:
                tl.qk=None; time.sleep(2+3*attempt)
        else: raise RuntimeError(f"row {r} of {qk} failed 8 times")
        ym=t.f-(r+.5)*px
        ux,uy=toutm.transform(xm[knots],np.full(len(knots),ym))      # 3857 -> UTM is smooth: 65 exact knots, linear in between
        x=np.interp(np.arange(len(xm)),knots,ux); y=np.interp(np.arange(len(xm)),knots,uy)
        ci=np.floor((x-X0)/30).astype(np.int64); ri=np.floor((Y1-y)/30).astype(np.int64)
        ok=(ci>=0)&(ci<W)&(ri>=0)&(ri<H); f=(ri*W+ci)[ok]; v=a[ok]
        if not len(f): return
        lo=f.min(); m=f.max()-lo+1; f=f-lo
        b=np.bincount(f,minlength=m); b3=np.bincount(f[v>=3],minlength=m); b5=np.bincount(f[v>=5],minlength=m); bh=np.bincount(f[v>=3],weights=v[v>=3],minlength=m)
        with lock:
            n[lo:lo+m]+=b.astype(np.int32); n3[lo:lo+m]+=b3.astype(np.int32); n5[lo:lo+m]+=b5.astype(np.int32); hs[lo:lo+m]+=bh
    with ThreadPoolExecutor(24) as ex:
        for k,_ in enumerate(ex.map(one,rows)):
            if k%2000==0: print(" ",k,flush=True)
env.__exit__(None,None,None)
nn=n.reshape(H,W).astype("float32"); ok=nn>=20
out=[np.where(ok,n3.reshape(H,W)/np.maximum(nn,1),np.nan),np.where(ok,n5.reshape(H,W)/np.maximum(nn,1),np.nan),
     np.where(n3.reshape(H,W)>0,hs.reshape(H,W)/np.maximum(n3.reshape(H,W),1),np.nan),nn]
prof=dict(driver="GTiff",height=H,width=W,count=4,dtype="float32",crs=f"EPSG:{EPSG}",transform=tf,compress="deflate",predictor=3,nodata=np.nan,tiled=True)
with rasterio.open(PROC/"canopy_meta_30m.tif","w",**prof) as d:
    for i,(k,a) in enumerate(zip(["canopy_frac_ge3m","canopy_frac_ge5m","canopy_h_mean_m","n_samples"],out),1): d.write(a.astype("float32"),i); d.set_band_description(i,k)
print("pixels with samples",ok.mean(),"mean frac>=3m",np.nanmean(out[0]),"mean samples",nn[ok].mean())
