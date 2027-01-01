import json,urllib.request,random,collections
B="https://statsapi.mlb.com/api/v1/"
J=lambda u:json.load(urllib.request.urlopen(B+u,timeout=40))
OP=json.load(open("r/opening.json"));random.seed(3)
OD={2017:"04-02",2018:"03-29",2019:"03-20",2021:"04-01",2022:"04-07",2023:"03-30",2024:"03-20",2025:"03-18",2026:"03-25"}
K=["plateAppearances","strikeOuts","hits","homeRuns","baseOnBalls"]
from collections import Counter
for y in OD:
    L=[x for x in OP["sp"] if x[0]==y and x[1]=="hitting"];S=random.sample([x for x in L if (x[5].get("plateAppearances") or 0)>=15],6)
    mx=max(x[5].get("gamesPlayed") or 0 for x in L);top=max(x[5].get("plateAppearances") or 0 for x in L);dup=Counter(x[2] for x in L).most_common(1);last="";bad=0
    for x in S:
        d=J(f"people/{x[2]}/stats?stats=gameLog&season={y}&group=hitting&gameType=S");g=[s for z in d["stats"] for s in z["splits"]]
        t=[sum(s["stat"].get(k) or 0 for s in g) for k in K];o=[x[5].get(k) or 0 for k in K];bad+=t!=o;last=max([last]+[s["date"] for s in g])
        if t!=o: print("   differ",y,x[2],o,t,len(g))
    sc=J(f"schedule?sportId=1&season={y}&gameType=S&fields=dates,date");print(y,"rows",len(L),"max G",mx,"max PA",top,"dup",dup,"6 players: mismatches",bad,"last game",last,"| S games last day on schedule",max(z["date"] for z in sc["dates"]),flush=True)
