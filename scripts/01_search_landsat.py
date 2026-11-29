"""Search Planetary Computer for Landsat 8/9 C2L2 scenes over Greater Cairo (summer Jun-Sep, winter Dec-Feb)."""
import json, collections, pystac_client, planetary_computer as pc
from common import *
cat=pystac_client.Client.open("https://planetarycomputer.microsoft.com/api/stac/v1",modifier=pc.sign_inplace)
out={}
for season,months,years,cc in [("summer",(6,7,8,9),range(2019,2026),10),("winter",(12,1,2),range(2020,2026),10)]:
    sel=[]
    for y in years:
        if season=="winter": rng=f"{y-1}-12-01/{y}-02-28"
        else: rng=f"{y}-06-01/{y}-09-30"
        s=cat.search(collections=["landsat-c2-l2"],bbox=BBOX_LL,datetime=rng,query={"eo:cloud_cover":{"lt":cc},"platform":{"in":["landsat-8","landsat-9"]}})
        for i in s.items():
            sel.append(dict(id=i.id,dt=i.datetime.isoformat(),cc=i.properties["eo:cloud_cover"],pr=(i.properties["landsat:wrs_path"],i.properties["landsat:wrs_row"]),sat=i.properties["platform"]))
    out[season]=sel
    print(season,len(sel),collections.Counter(s["pr"] for s in sel))
(RAW).mkdir(parents=True,exist_ok=True)
json.dump(out,open(RAW/"landsat_items.json","w"),indent=1)
