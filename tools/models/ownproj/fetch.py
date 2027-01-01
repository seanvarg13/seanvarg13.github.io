import urllib.request,json,os,sys
from concurrent.futures import ThreadPoolExecutor
def g(a):
    y,sp,gr=a;f=f"raw/{y}-{sp}-{gr}.json"
    if os.path.exists(f): return 0
    out=[];off=0
    while True:
        u=f"https://statsapi.mlb.com/api/v1/stats?stats=season&season={y}&sportId={sp}&group={gr}&playerPool=ALL&gameType=R&limit=2000&offset={off}"
        for t in range(4):
            try: d=json.load(urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0"}),timeout=40));break
            except Exception as e: d=None
        if d is None: print("FAIL",a);return 0
        st=d.get("stats") or [{}];sp_=st[0].get("splits",[]);out+=sp_;off+=len(sp_)
        if not sp_ or off>=st[0].get("totalSplits",0): break
    R=[[s["player"]["id"],s["player"].get("fullName"),(s.get("team")or{}).get("id"),(s.get("position")or{}).get("abbreviation"),(s.get("league")or{}).get("id"),s["stat"]] for s in out if "player" in s]
    json.dump(R,open(f,"w"));return len(R)
J=[(y,sp,gr) for y in range(2026,2002,-1) for sp in (1,11,12,13,14,16) for gr in ("hitting","pitching") if not(y==2020 and sp in(11,12,13,14,16))]
with ThreadPoolExecutor(8) as ex:
    for a,n in zip(J,ex.map(g,J)): print(a,n,flush=True)
