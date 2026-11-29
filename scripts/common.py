from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
RAW=ROOT/"data/raw"; PROC=ROOT/"data/processed"
SHARED=Path("/Users/khalid/projects/_shared_data")
HEAT=SHARED/"heat"
BBOX_LL=[30.8,29.7,31.9,30.4]
EPSG=32636

def grid():
    from pyproj import Transformer
    import numpy as np
    from rasterio.transform import from_origin
    t=Transformer.from_crs(4326,EPSG,always_xy=True)
    x0,y0=t.transform(BBOX_LL[0],BBOX_LL[1]); x1,y1=t.transform(BBOX_LL[2],BBOX_LL[3])
    # use full bbox envelope: sample corners
    xs=[];ys=[]
    for lo in (BBOX_LL[0],BBOX_LL[2]):
        for la in (BBOX_LL[1],BBOX_LL[3]):
            a,b=t.transform(lo,la);xs.append(a);ys.append(b)
    X0=np.floor(min(xs)/30)*30;X1=np.ceil(max(xs)/30)*30;Y0=np.floor(min(ys)/30)*30;Y1=np.ceil(max(ys)/30)*30
    W=int((X1-X0)/30);H=int((Y1-Y0)/30)
    return from_origin(X0,Y1,30,30),W,H
