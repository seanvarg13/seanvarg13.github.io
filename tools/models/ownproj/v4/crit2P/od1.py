import json,urllib.request,collections,datetime
from concurrent.futures import ThreadPoolExecutor
B="https://statsapi.mlb.com/api/v1/"
def J(u):
    for t in range(4):
        try: return json.load(urllib.request.urlopen(B+u,timeout=60))
        except Exception as e: err=e
    print("FAIL",u);return {}
OD={2013:"03-31",2014:"03-22",2015:"04-05",2016:"04-03",2017:"04-02",2018:"03-29",2019:"03-20",2020:"07-23",2021:"04-01",2022:"04-07",2023:"03-30",2024:"03-20",2025:"03-18",2026:"03-25"}   # first game of the season, Japan / Korea / Sydney included
MAIN={2019:"03-28",2024:"03-28",2025:"03-27",2014:"03-30"}
T=[t["id"] for t in J("teams?sportId=1&season=2025")["teams"]];day=lambda y,s,k:(datetime.date(y,*map(int,s.split("-")))+datetime.timedelta(k)).isoformat()
def ro(a):
    y,d,t,k=a;return [(y,k,p["person"]["id"],t,(p.get("status") or {}).get("code")) for p in J(f"teams/{t}/roster?rosterType=40Man&date={d}").get("roster",[])]
L=[(y,day(y,OD[y],-1),t,"first-1") for y in OD for t in T]+[(y,day(y,MAIN.get(y,OD[y]),-1),t,"main-1") for y in OD for t in T]
with ThreadPoolExecutor(6) as ex: R=[x for r in ex.map(ro,L) for x in r]
json.dump(R,open("od1.json","w"))
o={(a[0],a[1]):(a[2],a[3]) for a in json.load(open("full/opening.json"))["od"]}
for k in("main-1","first-1"):
    v={(y,i):(t,s) for y,kk,i,t,s in R if kk==k}
    for y in OD:
        a={x for x in o if x[0]==y};b={x for x in v if x[0]==y};c=collections.Counter((v[x][1],o[x][1]) for x in a&b if v[x][1]!=o[x][1])
        print(k,y,len(a),len(b),"only OD",len(a-b),"only earlier",len(b-a),"team changed",sum(o[x][0]!=v[x][0] for x in a&b),"status changed",c.most_common(5))
# back-dated IL moves after opening day
for y in(2018,2021,2022,2023,2024,2025,2026):
    d=MAIN.get(y,OD[y]);tr=J(f"transactions?startDate={day(y,d,1)}&endDate={day(y,d,5)}&sportId=1").get("transactions",[])
    q=[(x["person"]["id"],x["date"],x.get("effectiveDate"),x["description"][:120]) for x in tr if "injured list" in (x.get("description") or "")+"" or "disabled list" in (x.get("description") or "") if "placed" in x["description"]]
    print(y,len(q),"placed 1-5 days after; status we hold:",collections.Counter(o.get((y,i),("","-"))[1] for i,*_ in q),[z for z in q if (o.get((y,z[0])) or ("",""))[1][:1]=="D"][:3])
