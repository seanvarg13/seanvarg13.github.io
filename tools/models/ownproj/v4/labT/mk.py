import re
S=lambda f:open(f).read()
a=S("feats.py");a=a[:a.index('if __name__=="__main__"')]
m=S("m.py").replace("from feats import *\n","")
s1=S("st1.py").replace("from m import *\n","");s1=s1[:s1.index('if __name__')]
s2=S("st2.py").replace("from st1 import *\n","");s2=s2[:s2.index('if __name__')]
c=S("cl.py").replace("from st2 import *\n","")
s3=S("st3.py").replace("from cl import *\n","");s3=s3[:s3.index('if __name__')]
pf=[l for l in S("s2.py").split("\n") if l.startswith("HF=") or l.startswith("PF=")]
s4=S("st4.py").replace("from st3 import *\n","").replace("from s2 import HF,PF\n","\n".join(pf)+"\n")
src="\n".join([a,m,s1,s2,c,s3,s4])
src=re.sub(r'f"(feat|s1|tf|club|sh)-',r'f"cache/\1-',src)
head='''"""Playing time (PA, BF) and pitchers' SV/G, HLD/G, W/G, walk-forward: season Y from data public before its first game.
python3 final.py            fits both versions, writes preds.pkl {(id, year): {"od": {...}, "jan": {...}}} and prints 2018-22
python3 final.py look       also scores 2023-26 (each such run is a look: write it in LOOKS.txt)
Inputs: raw/ (season lines by level), people.json, sc.pkl, wh.json (rivals' scores), api/ (fetchT.py, fetchR.py, fetchD.py: MLB Stats API only)
"od" = the day before the season (rosters with status, spring lines); "jan" = mid-January (40-man of Jan 15, moves to then)"""
import os
os.makedirs("cache",exist_ok=True)
'''
tail='''
WT={"PA":(.4,.4,.2),"BF":(.4,.4,.2),"SV":(.6,.2,.2),"HLD":(.6,.2,.2),"W":(.6,.2,.2)}
def fit_all(ver,st,uncond=False):
    gr="hitting" if st=="PA" else "pitching";out={};vol=st in("PA","BF")
    for Y in range(2018,2028 if ver=="jan" and not uncond else 2027):
        r,X=mat(gr,ver,Y);y=r.y.values;pa=r.PA.values;tr=y<Y;te=y==Y
        if vol: tt=pa*sc2(y);W=np.where(y==2020,.4,1.);lg=0
        else:
            t=r["t"+st].values/np.maximum(r.G.values,1);tt=t.copy();W=pa
            for z in np.unique(y[tr]): u=y==z;tt[u]-=np.average(t[u],weights=pa[u])
            u=y==Y-1;lg=np.average(t[u],weights=pa[u])
        a=(X[tr],tt[tr],W[tr],X[te]);e,h,l=WT[st];p=e*et(*a,300,ms=5)+h*hgb(*a,4)+l*ridge(*a)
        if Y==2020 and vol: p=p/2.7
        out[Y]=(r.id.values[te],np.maximum(p+lg,5 if vol else 0),pa[te],None if vol else t[te]);print(ver,st,Y,flush=True)
    return out
def uncond(ver,st):
    """the same inputs, trained with everybody on a roster (zeros in); a man nobody had on a roster gets 100, as Whiffs gives the rivals"""
    gr="hitting" if st=="PA" else "pitching";R=build(gr,ver);c=[k for k in R if k[:2]=="x_"];y=R.y.values;kn=known(R);out={}
    for Y in range(2018,2027):
        X=np.hstack([R[c].values.astype(float),teamf(gr,ver,Y).values,extra(R,ver)]+([shf(ver,Y).values] if st!="PA" else []));tr=(y<Y)&kn;te=(y==Y)&(R.PA.values>0)
        a=(X[tr],(R.PA.values*sc2(y))[tr],np.where(y==2020,.4,1.)[tr],X[te]);p=.4*et(*a,200,ms=5)+.4*hgb(*a,2)+.2*ridge(*a);p=np.where(kn[te],np.maximum(p,0),100.);out[Y]=(R.id.values[te],p/(2.7 if Y==2020 else 1),R.PA.values[te],None)
    return out
def sco(o,Y):
    _,p,pa,t=o[Y];return rm(pa,p) if t is None else wr(t,p,pa)
if __name__=="__main__":
    fn="cache/final.pkl"
    if os.path.exists(fn): F=pickle.load(open(fn,"rb"))
    else:
        F={(v,s):fit_all(v,s) for v in("od","jan") for s in WT};F.update({(v+" zeros",s):uncond(v,s) for v in("od","jan") for s in("PA","BF")});pickle.dump(F,open(fn,"wb"))
    P={}
    for (v,s),o in F.items():
        if " " in v: continue
        for Y,(i,p,_,_) in o.items():
            for a,b in zip(i,p): P.setdefault((int(a),int(Y)),{}).setdefault(v,{})[s if s in("PA","BF") else s+"/G"]=float(b)
    pickle.dump(P,open("preds.pkl","wb"))
    SETS=[("2018-22",(2018,2019,2021,2022))]+([("2023-26",(2023,2024,2025,2026)),("2018-26",(2018,2019,2021,2022,2023,2024,2025,2026)),("2021-26",range(2021,2027)),("2025-26",(2025,2026))] if "look" in sys.argv else [])
    for s in WT:
        nm=s if s in("PA","BF") else s+"/G";k=1 if s in("PA","BF") else 1e4;pt="batting" if s=="PA" else "pitching"
        for n,ys in SETS:
            print("\\n"+nm,n)
            for v in("od","jan","od zeros","jan zeros"):
                if (v,s) in F: e=[sco(F[(v,s)],Y)*k for Y in ys];print("  ours "+v.ljust(12),round(float(np.mean(e)),1),[round(float(x),1) for x in e])
            for sy in("Steamer","ZiPS","Razzball","ATC","The BAT","The BAT X","Depth Charts","OOPSY","Aggregate"):
                e=[[q["wla_rmse"]*k for q in RV[str(Y)] if q["system"]==sy and q["player_type"]==pt and q["stat"]==nm] for Y in ys]
                if all(e): print("  "+sy.ljust(17),round(float(np.mean(e)),1),[round(q[0],1) for q in e])
'''
open("final.py","w").write(head+src+tail)
