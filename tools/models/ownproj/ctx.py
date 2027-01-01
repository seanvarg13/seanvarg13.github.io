import json,urllib.request
from concurrent.futures import ThreadPoolExecutor
def J(u):
    for t in range(4):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0"}),timeout=40))
        except Exception as e: err=e
    print("FAIL",u[-90:],err);return {}
B="https://statsapi.mlb.com/api/v1/"
OD={2013:"03-31",2014:"03-30",2015:"04-05",2016:"04-03",2017:"04-02",2018:"03-29",2019:"03-28",2020:"07-23",2021:"04-01",2022:"04-07",2023:"03-30",2024:"03-28",2025:"03-27",2026:"03-25"}
T=[t["id"] for t in J(B+"teams?sportId=1&season=2025")["teams"]]
def ro(a):
    y,t=a;d=J(f"{B}teams/{t}/roster?rosterType=40Man&date={y}-{OD[y]}");return [(y,p["person"]["id"],t,p.get("position",{}).get("abbreviation")) for p in d.get("roster",[])]
def sp(a):
    y,g=a;d=J(f"{B}teams/stats?season={y}&sportIds=1&group={g}&stats=statSplits&sitCodes=h,a&gameType=R&limit=500");return [(y,g,x["team"]["id"],x["split"]["code"],x["stat"]) for s in d.get("stats",[]) for x in s["splits"]]
with ThreadPoolExecutor(8) as ex:
    R=[x for r in ex.map(ro,[(y,t) for y in OD for t in T]) for x in r];P=[x for r in ex.map(sp,[(y,g) for y in range(2009,2027) for g in("hitting","pitching")]) for x in r]
json.dump({"ro":R,"sp":P},open("ctx.json","w"));print(len(R),len(P));from collections import Counter;print(Counter(x[0] for x in R));print(P[0])
