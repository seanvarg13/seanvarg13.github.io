# extra public inputs from MLB's Stats API: late-season and late-spring lines, fielding starts, transactions
import json,urllib.request,datetime as D,os
from concurrent.futures import ThreadPoolExecutor
B="https://statsapi.mlb.com/api/v1/"
def J(u):
    for t in range(5):
        try: return json.load(urllib.request.urlopen(u,timeout=90))
        except Exception as e: err=e
    print("FAIL",u[-120:],err,flush=True);return {}
OD={2013:"03-31",2014:"03-30",2015:"04-05",2016:"04-03",2017:"04-02",2018:"03-29",2019:"03-28",2020:"07-23",2021:"04-01",2022:"04-07",2023:"03-30",2024:"03-28",2025:"03-27",2026:"03-25"}
END={2011:"09-28",2012:"10-03",2013:"09-29",2014:"09-28",2015:"10-04",2016:"10-02",2017:"10-01",2018:"09-30",2019:"09-29",2020:"09-27",2021:"10-03",2022:"10-05",2023:"10-01",2024:"09-29",2025:"09-28",2026:"09-27"}
def q(u):
    o=[];off=0
    while True:
        d=J(f"{u}&limit=2000&offset={off}");s=(d.get("stats") or [{}])[0];r=s.get("splits",[]);o+=r;off+=len(r)
        if not r or off>=s.get("totalSplits",0): return [(x["player"]["id"],(x.get("team") or {}).get("id"),(x.get("position") or {}).get("abbreviation"),x["stat"]) for x in o if "player" in x]
def dr(y,g,a,b,gt): return q(f"{B}stats?stats=byDateRange&startDate={a}&endDate={b}&group={g}&playerPool=ALL&sportId=1&gameType={gt}&season={y}")
JB=[]
for y in END:
    e=D.date.fromisoformat(f"{y}-{END[y]}")
    for g in("hitting","pitching"):
        for k,n in(("l30",30),("l75",75)): JB.append((f"{k}-{y}-{g}",lambda y=y,g=g,a=e-D.timedelta(n if y!=2020 else n//2),e=e:dr(y,g,a,e,"R")))
    JB.append((f"fld-{y}",lambda y=y:q(f"{B}stats?stats=season&season={y}&group=fielding&playerPool=ALL&sportId=1&gameType=R")))
for y in OD:
    e=D.date.fromisoformat(f"{y}-{OD[y]}")-D.timedelta(1)
    for g in("hitting","pitching"): JB.append((f"spl-{y}-{g}",lambda y=y,g=g,e=e:dr(y,g,e-D.timedelta(13),e,"S")))
for y in range(2012,2027):
    for m in range(1,13):
        a=D.date(y,m,1);b=(D.date(y+(m==12),m%12+1,1)-D.timedelta(1))
        if b>D.date(2026,12,31): b=D.date(2026,12,31)
        JB.append((f"tx-{y}-{m:02d}",lambda a=a,b=b:[(t.get("date"),t.get("effectiveDate"),t.get("typeCode"),(t.get("person") or {}).get("id"),(t.get("toTeam") or {}).get("id"),t.get("description")) for t in J(f"{B}transactions?startDate={a}&endDate={b}&sportId=1").get("transactions",[])]))
os.makedirs("api",exist_ok=True)
def go(j):
    f=f"api/{j[0]}.json"
    if os.path.exists(f): return
    r=j[1]()
    if r: json.dump(r,open(f,"w"))
    else: print("empty",j[0],flush=True)
if __name__=="__main__":
    with ThreadPoolExecutor(5) as ex: list(ex.map(go,JB))
    print("done",len(os.listdir("api")))
