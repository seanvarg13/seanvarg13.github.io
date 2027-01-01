import json,urllib.request
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
def J(u):
    for t in range(4):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0"}),timeout=40))
        except Exception as e: err=e
    print("FAIL",u[-90:],err);return {}
B="https://statsapi.mlb.com/api/v1/";END={2012:"10-03",2013:"09-29",2014:"09-28",2015:"10-04",2016:"10-02",2017:"10-01",2018:"09-30",2019:"09-29",2020:"09-27",2021:"10-03",2022:"10-05",2023:"10-01",2024:"09-29",2025:"09-28",2026:"09-27"}
T=[t["id"] for t in J(B+"teams?sportId=1&season=2025")["teams"]]
def f(a):
    y,k,dt,t=a;d=J(f"{B}teams/{t}/roster?rosterType=40Man&date={y}-{dt}");return [(y,k,p["person"]["id"],t,(p.get("status") or {}).get("code")) for p in d.get("roster",[])]
L=[(y,"end",e,t) for y,e in END.items() for t in T]+[(y,"jul","07-10",t) for y in END if y!=2020 for t in T]+[(2027,"now","01-01",t) for t in T]
with ThreadPoolExecutor(10) as ex: R=[x for r in ex.map(f,L) for x in r]
json.dump(R,open("il.json","w"));print(len(R))
for k in("end","jul","now"): print(k,Counter(x[4] for x in R if x[1]==k).most_common(9))
print(Counter((x[0],x[4][:1]) for x in R if x[1]=="end" and x[4] and x[4][0]=="D").most_common(16))
