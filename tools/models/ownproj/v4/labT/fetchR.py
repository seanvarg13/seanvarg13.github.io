from fetchT import *
OD2={**OD,2007:"04-01",2008:"03-30",2009:"04-05",2010:"04-04",2011:"03-31",2012:"04-04"}
EN2={**END,2006:"10-01",2007:"09-30",2008:"09-28",2009:"10-04",2010:"10-03"}
T=[t["id"] for t in J(B+"teams?sportId=1&season=2025")["teams"]]
def ro(dt):
    return [x for t in T for x in [(p["person"]["id"],t,(p.get("status") or {}).get("code"),(p.get("position") or {}).get("abbreviation")) for p in J(f"{B}teams/{t}/roster?rosterType=40Man&date={dt}").get("roster",[])]]
JB=[]
for y in OD2: JB.append((f"rod-{y}",lambda y=y:ro(f"{y}-{OD2[y]}")))
for y in range(2007,2028): JB.append((f"rjan-{y}",lambda y=y:ro(f"{y}-01-15" if y<2027 else "2027-01-01")))
for y in EN2: JB.append((f"rend-{y}",lambda y=y:ro(f"{y}-{EN2[y]}")))
for y in range(2012,2027):
    if y!=2020: JB.append((f"rjul-{y}",lambda y=y:ro(f"{y}-07-10")))
for y in range(2007,2013):
    e=D.date.fromisoformat(f"{y}-{OD2[y]}")-D.timedelta(1)
    for g in("hitting","pitching"): JB.append((f"spl-{y}-{g}",lambda y=y,g=g,e=e:dr(y,g,e-D.timedelta(13),e,"S")))
for y in range(2007,2027):
    for g in("hitting","pitching"): JB.append((f"spr-{y}-{g}",lambda y=y,g=g:q(f"{B}stats?stats=season&season={y}&group={g}&playerPool=ALL&sportId=1&gameType=S")))
for y in range(2006,2011):
    e=D.date.fromisoformat(f"{y}-{EN2[y]}")
    for g in("hitting","pitching"):
        for k,n in(("l30",30),("l75",75)): JB.append((f"{k}-{y}-{g}",lambda y=y,g=g,a=e-D.timedelta(n),e=e:dr(y,g,a,e,"R")))
    JB.append((f"fld-{y}",lambda y=y:q(f"{B}stats?stats=season&season={y}&group=fielding&playerPool=ALL&sportId=1&gameType=R")))
for y in range(2009,2012):
    for m in range(1,13):
        a=D.date(y,m,1);b=(D.date(y+(m==12),m%12+1,1)-D.timedelta(1))
        JB.append((f"tx-{y}-{m:02d}",lambda a=a,b=b:[(t.get("date"),t.get("effectiveDate"),t.get("typeCode"),(t.get("person") or {}).get("id"),(t.get("toTeam") or {}).get("id"),t.get("description")) for t in J(f"{B}transactions?startDate={a}&endDate={b}&sportId=1").get("transactions",[])]))
with ThreadPoolExecutor(5) as ex: list(ex.map(go,JB))
print("done",len(os.listdir("api")))
