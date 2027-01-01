import json,urllib.request,pandas as pd,time,os
d=pd.read_pickle("all-hitting.pkl");ids=sorted({int(i) for i in d[(d.sp==1)&(d.y>=2008)&(d.pos!="P")].id});out={}
print(len(ids))
for k in range(0,len(ids),100):
    u="https://statsapi.mlb.com/api/v1/people?personIds="+",".join(map(str,ids[k:k+100]))+"&hydrate=draft"
    for t in range(4):
        try: r=json.load(urllib.request.urlopen(u,timeout=60));break
        except Exception as e: print(e);time.sleep(2);r={}
    for p in r.get("people",[]):
        out[p["id"]]={"c":p.get("birthCountry"),"b":(p.get("batSide") or {}).get("code"),"deb":p.get("mlbDebutDate"),"dr":[(q.get("year"),q.get("pickNumber"),q.get("signingBonus"),q.get("rank"),(q.get("school") or {}).get("schoolClass"),q.get("isPass")) for q in p.get("drafts",[])]}
json.dump(out,open("draft.json","w"));print(len(out),list(out.items())[2000:2003])
