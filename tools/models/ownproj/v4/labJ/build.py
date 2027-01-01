# lines.csv (every listed player's NPB / KBO seasons, source and second-source check) and leagues.csv
import pandas as pd,numpy as np,os,glob,json
from wikitab import lines
import klist;from kcand import Y,NM
import re
EX={605137,499864}
K=[a for a in klist.go()[0] if a[1] not in EX]
bn=pd.read_pickle("npb-h.pkl");pn=pd.read_pickle("npb-p.pkl");C=["PA","SO","BB","HBP","HR","S","D","T","N","ER","IP3","AB","H"]
def web(i):
    o={}
    for l in("ja","ko"):
        f=f"web/{l}/p{i}.html"
        if os.path.exists(f):
            z={}
            for k,y,t,lg,v in lines(open(f,errors="replace").read()):
                if lg=="?" : continue
                # several clubs a season: added up; a repeated table is skipped
                if (k,y,lg) in z and z[k,y,lg][0]!=t: a=z[k,y,lg];z[k,y,lg]=(a[0]+"+"+t,{c:(a[1].get(c) or 0)+(v.get(c) or 0) for c in set(a[1])|set(v)})
                else: z.setdefault((k,y,lg),(t,v))
            o[l]={a:b[1] for a,b in z.items()}
    return o
R=[]
from kblg import rows as orow
OFF={}
for f in glob.glob("web/off/*.html"):
    i,pc,k=os.path.basename(f)[:-5].split("-");fl=lambda v:float(v.replace(",","") or 0)
    for x in orow(open(f,errors="replace").read())[1:]:
        if not re.fullmatch(r"\d{4}",x[0]): continue
        y=int(x[0])
        if k=="H": v=dict(zip(["G","AB","R","H","D","T","HR"],map(fl,x[3:10])));v.update(BB=fl(x[14]),HBP=fl(x[15]),SO=fl(x[16]))
        else: v=dict(zip(["PA","IP","H","HR","BB","HBP","SO","R","ER"],map(fl,x[11:20])))
        o=OFF.setdefault(int(i),{}).setdefault((k,y),{})
        for c in v: o[c]=o.get(c,0)+v[c]
def chk(a,b,cs): 
    if b is None: return "no second source"
    d=[f"{c} {a.get(c)}/{b.get(c)}" for c in cs if a.get(c) is not None and b.get(c) is not None and a[c]!=b[c]]
    return "; ".join(d) if d else "ok"
def put(k,i,y,lg,v,src,ck):
    r=dict(pool=k,id=i,name=NM.get(i),y=y,lg=lg,src=src,check=ck,PA=v["PA"],SO=v["SO"],BB=v["BB"],HBP=v["HBP"],HR=v["HR"],ER=v.get("ER"),OUTS=v.get("IP"),H=v["H"],AB=v.get("AB"),D=v.get("D"),T=v.get("T"));R.append(r)
ids={};WB={}
for a in K: ids[a[1]]=1
for i in set(ids)|{int(f[8:-5]) for f in glob.glob("web/ja/p*.html")}|set(OFF): WB[i]=web(i)
for i,w in WB.items():
    for k,cs in(("H",["PA","AB","H","D","T","HR","BB","HBP","SO"]),("P",["IP","H","HR","BB","HBP","SO","ER"])):
        for y in range(2005,2027):
            f=OFF.get(i,{}).get((k,y))
            a=[("eng.koreabaseball.com",dict(f or {}))]*((f or {}).get("AB" if k=="H" else "PA",0)>0)+[(l,w[l].get((k,y,"KBO"))) for l in("ja","ko") if l in w and w[l].get((k,y,"KBO"))]
            if not a: continue
            l,v=a[0];ck=chk(v,a[1][1] if len(a)>1 else None,cs)
            v=dict(v)
            for l2,u in a[1:]:
                for c in u:
                    if v.get(c) is None: v[c]=u[c]
            if k=="H" and v.get("PA") is None and v.get("AB"): v["PA"]=round((v["AB"]+v["BB"]+v["HBP"])*1.0135);ck+=" (PA from AB)"
            if k=="P" and v.get("PA") is None and v.get("IP"): v["PA"]=round(v["IP"]*.98+v["H"]+v["BB"]+(v["HBP"] or 0));ck+=" (BF from outs)"
            if any(v.get(c) is None for c in("PA","SO","BB","HBP","HR","H")): print("gap",i,NM.get(i),k,y,v);continue
            put(k,i,y,"KBO",v,l if "." in l else l+".wikipedia",ck)
for k,d in(("H",bn),("P",pn)):
    c=["PA","AB","H","D","T","HR","BB","HBP","SO"] if k=="H" else ["BF","OUTS","H","HR","BB","HBP","SO","ER"]
    for (i,y),r in d.groupby(["id","y"])[c].sum().iterrows():
        v=r.to_dict()
        if k=="P": v["PA"]=v["BF"];v["IP"]=v["OUTS"]
        w=WB.get(int(i),{});u=next((w[l][k,y,"NPB"] for l in w if (k,y,"NPB") in w[l]),None)
        put(k,int(i),int(y),"NPB",v,"npb.jp",chk(v,u,[q for q in("PA","IP","H","HR","BB","HBP","SO","ER") if q in v]))
L=pd.DataFrame(R)
L["rule"]=np.where(L.pool=="H",L.PA>=100,L.OUTS>=90).astype(int)
# only men with an MLB season in the three years after a season that meets the rule
ok=[]
for (k,i),g in L[L.rule==1].groupby(["pool","id"]):
    if any(y-3<=v<y for y in Y.get(i,[]) for v in g.y): ok.append((k,i))
L["use"]=[int((k,i) in set(ok)) for k,i in zip(L.pool,L.id)];L=L[L.use==1]
L["D"]=L.D.astype(float);L["T"]=L["T"].astype(float);L["S"]=L.H-L.HR-L.D.fillna(0)-L["T"].fillna(0);L["N"]=L.H-L.HR
L.loc[L.pool=="P",["S","D","T"]]=np.nan;L["BIP"]=L.PA-L.SO-L.BB-L.HBP;L["BIN"]=L.BIP-L.HR
L=L.sort_values(["pool","name","y"]);L.to_csv("lines.csv",index=False)
# leagues
b=pd.read_pickle("npb-hit.pkl").groupby("y")[["PA","SO","BB","HBP","HR","H","D","T"]].sum();b["S"]=b.H-b.D-b["T"]-b.HR;b["N"]=b.H-b.HR;b["BIP"]=b.PA-b.SO-b.BB-b.HBP;b["BIN"]=b.BIP-b.HR
DEN=dict(SO="PA",BB="PA",HBP="PA",HR="BIP",S="BIN",D="BIN",T="BIN",N="BIN");o=[]
kb=pd.read_csv("kbo-league-fit.csv").set_index("y");e=kb.loc[2008:2013,list(DEN)].mean()
for k in"HP":
    for y in range(2005,2027):
        if y in b.index: o.append(dict(lg="NPB",pool=k,y=y,**{c:b.loc[y,c]/b.loc[y,DEN[c]] for c in DEN}))
        r=(kb.loc[y,list(DEN)]+e)/2 if 2008<=y<=2013 else e if y<2008 else kb.loc[y,list(DEN)]
        o.append(dict(lg="KBO",pool=k,y=y,**r.to_dict()))
pd.DataFrame(o).to_csv("leagues.csv",index=False)
print(L.groupby(["pool","lg"]).agg(n=("id","size"),men=("id","nunique")),L.groupby("pool").id.nunique())
print(L.check.str.replace(r"[\d./]+","#",regex=True).value_counts().head(8))
print(L[~L.check.str.startswith(("ok","no sec"))][["name","y","lg","check"]].to_string())
