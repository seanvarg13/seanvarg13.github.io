import json,urllib.request,datetime,sys
B="https://statsapi.mlb.com/api/v1/"
def J(u):
    for t in range(4):
        try: return json.load(urllib.request.urlopen(B+u,timeout=90))
        except Exception as e: err=e
    print("FAIL",u,err);return {}
M={2013:"03-31",2014:"03-22",2015:"04-05",2016:"04-03",2017:"04-02",2018:"03-29",2019:"03-20",2020:"07-23",2021:"04-01",2022:"04-07",2023:"03-30",2024:"03-20",2025:"03-18",2026:"03-25"}
old={};
for r in json.load(open("full/opening.json"))["sp"]:
    if r[1]=="pitching": old.setdefault(r[0],{}).setdefault(r[2],[]).append(r[5].get("battersFaced",0))
out=[]
for y,d in M.items():
    e=(datetime.date(y,*map(int,d.split("-")))-datetime.timedelta(1)).isoformat();o=[];off=0
    while True:
        s=(J(f"stats?stats=byDateRange&season={y}&sportId=1&group=pitching&playerPool=ALL&gameType=S&startDate={y}-02-01&endDate={e}&limit=1000&offset={off}").get("stats") or [{}])[0];r=s.get("splits",[]);o+=r;off+=len(r)
        if not r or off>=s.get("totalSplits",0): break
    n={}
    for s in o: n.setdefault(s["player"]["id"],[]).append(s["stat"].get("battersFaced",0));out.append([y,"pitching",s["player"]["id"],(s.get("team") or {}).get("id"),"P",s["stat"]])
    a={i:sum(v) for i,v in old[y].items()};b={i:sum(v) for i,v in n.items()}
    print(y,e,"season file",len(a),sum(a.values()),"| cut at day before",len(b),sum(b.values()),"players differing",sum(a.get(i,0)!=b.get(i,0) for i in set(a)|set(b)),"strikes key",sum("strikes" in s["stat"] for s in o),flush=True)
json.dump(out,open("sp1.json","w"))
