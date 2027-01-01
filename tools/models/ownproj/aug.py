import json,re,pickle,os
from base import *
SITE=os.environ["SITE"]+"/"
F=json.loads(open(SITE+"hist/fgproj-2027.js").read().split("=",1)[1].strip().rstrip(";"));IL=json.load(open("../il.json"));cx=json.load(open("../ctx.json"))
now=[(i,t) for y,k,i,t,c in IL if k=="now"];cx["ro"]+=[[2027,i,t,(PE.get(str(i)) or [None]*6)[5]] for i,t in now];json.dump(cx,open("ctx.json","w"))
for gr,k in(("hitting","H"),("pitching","P")):
    d=load(gr);d=d[d.y<2027];p=d[d.pos=="P"] if gr=="pitching" else d[d.pos!="P"]
    rec=set(d[d.y>=2024].id);ids={int(i) for i in F[k]}|set(p[(p.y==2026)&(p.sp==1)&(p.PA>=20)].id)|({i for i,_ in now}&set(p[p.y==2026].id));no=[i for i in F[k] if int(i) not in rec];ids=sorted(ids&rec)
    n=pd.DataFrame({"y":2027,"sp":1,"id":ids});n["pos"]="P" if gr=="pitching" else "X";n["name"]="";n["team"]=0;n["lg"]=0;by=d.groupby("id").by.first();n["by"]=n.id.map(by)
    for c in d.columns:
        if c not in n:n[c]=0.
    for c in("PA","BIP"):n[c]=1.
    pd.concat([d,n[d.columns]],ignore_index=True).to_pickle(f"all-{gr}.pkl");print(gr,len(ids),"no US record in three years:",no)
