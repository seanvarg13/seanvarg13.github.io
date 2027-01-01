import json,urllib.request
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
B="https://statsapi.mlb.com/api/v1/"
def J(u):
    for t in range(4):
        try: return json.load(urllib.request.urlopen(u,timeout=40))
        except Exception as e: err=e
    print("FAIL",u[-80:],err);return {}
OD={2013:"03-31",2014:"03-30",2015:"04-05",2016:"04-03",2017:"04-02",2018:"03-29",2019:"03-28",2020:"07-23",2021:"04-01",2022:"04-07",2023:"03-30",2024:"03-28",2025:"03-27",2026:"03-25"}
T=[t["id"] for t in J(B+"teams?sportId=1&season=2025")["teams"]]
def ro(a):
    y,t=a;return [(y,p["person"]["id"],t,(p.get("status") or {}).get("code")) for p in J(f"{B}teams/{t}/roster?rosterType=40Man&date={y}-{OD[y]}").get("roster",[])]
def sp(a):
    y,g=a;o=[];off=0
    while True:
        d=J(f"{B}stats?stats=season&season={y}&sportId=1&group={g}&playerPool=ALL&gameType=S&limit=2000&offset={off}");s=(d.get("stats") or [{}])[0];r=s.get("splits",[]);o+=r;off+=len(r)
        if not r or off>=s.get("totalSplits",0): break
    return [(y,g,s["player"]["id"],(s.get("team") or {}).get("id"),(s.get("position") or {}).get("abbreviation"),s["stat"]) for s in o if "player" in s]
with ThreadPoolExecutor(10) as ex:
    A=[x for r in ex.map(ro,[(y,t) for y in OD for t in T]) for x in r];S=[x for r in ex.map(sp,[(y,g) for y in range(2013,2027) for g in("hitting","pitching")]) for x in r]
json.dump({"od":A,"sp":S},open("opening.json","w"));print(len(A),len(S),Counter(x[3] for x in A).most_common(8),sorted(Counter((x[0],x[1][0]) for x in S).items()))
