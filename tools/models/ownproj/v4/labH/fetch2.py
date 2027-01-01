import json,urllib.request,time
from collections import Counter
B="https://statsapi.mlb.com/api/v1/"
def J(u):
    for t in range(4):
        try: return json.load(urllib.request.urlopen(u,timeout=60))
        except Exception as e: err=e;time.sleep(1)
    print("FAIL",u[-80:],err);return {}
def sp(y,g,s,gt):
    o=[];off=0
    while True:
        d=J(f"{B}stats?stats=season&season={y}&sportId={s}&group={g}&playerPool=ALL&gameType={gt}&limit=2000&offset={off}");q=(d.get("stats") or [{}])[0];r=q.get("splits",[]);o+=r;off+=len(r)
        if not r or off>=q.get("totalSplits",0): break
    return [(y,g,a["player"]["id"],(a.get("team") or {}).get("id"),(a.get("league") or {}).get("abbreviation") or (a.get("league") or {}).get("name"),a["stat"]) for a in o if "player" in a]
S=[x for y in range(2005,2013) for x in sp(y,"hitting",1,"S")];print(Counter(x[0] for x in S))
O={"sp0":S}
for s,gt,k in((17,"R","win"),(23,"R","ind"),(1,"P","post")):
    O[k]=[x for y in range(2009,2026) for x in sp(y,"hitting",s,gt)];print(k,Counter(x[0] for x in O[k]),Counter(x[4] for x in O[k]).most_common(12),flush=True)
T=[t["id"] for t in J(B+"teams?sportId=1&season=2025")["teams"]]
OD={2008:"04-01",2009:"04-06",2010:"04-05",2011:"04-01",2012:"04-05"}
O["od0"]=[(y,p["person"]["id"],t,(p.get("status") or {}).get("code")) for y in OD for t in T for p in J(f"{B}teams/{t}/roster?rosterType=40Man&date={y}-{OD[y]}").get("roster",[])]
print(Counter((x[0],x[3]) for x in O["od0"]).most_common(20))
json.dump(O,open("open2.json","w"))
