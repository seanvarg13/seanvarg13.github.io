from t1 import *
from base import load
import json
def blocks3():
    d=load("hitting").copy();d["TOF"]=d.BB+d.HBP+d.S;d["ATT"]=d.SB+d.CS;d["XR"]=d.R-d.HR;d["XI"]=d.RBI-d.HR
    cs=["PA","TOF","ATT","SB","CS","R","RBI","XR","XI","G","HR"];ix={c:j for j,c in enumerate(cs)};n0=d[d.pos!="P"]
    L=n0.groupby(["y","sp","lg"])[cs].sum();Li={k:v for k,v in zip(L.index,L.values)};L1=n0.groupby(["y","sp"])[cs].sum();L1i={k:v for k,v in zip(L1.index,L1.values)}
    rows={}
    for t in d[["id","y","sp","lg"]+cs].itertuples(index=False): rows.setdefault((t[0],t[1]),[]).append((t[2],t[3],np.array(t[4:],float)))
    K=[("SB","TOF",25),("ATT","TOF",20),("SB","ATT",15),("R","PA",200),("RBI","PA",200),("XR","PA",200),("XI","PA",200)];R=len(ro);Z=np.zeros((R,len(K)*5))
    for r,(i,y) in enumerate(zip(ro.id,ro.y)):
        nn=np.zeros((len(K),5));xx=np.zeros_like(nn)
        for t in range(4):
            for sp,lg,v in rows.get((i,y-1-t),()):
                g=Li[(y-1-t,sp,lg)] if (y-1-t,sp,lg) in Li else L1i[(y-1-t,sp)];m1=L1i.get((y-1-t,1))
                for j,(a,b,k) in enumerate(K):
                    rt=g[ix[a]]/max(g[ix[b]],1);scal=1/rt if a in("SB","ATT") and b=="TOF" else 1.;e=(v[ix[a]]-v[ix[b]]*rt)*scal;n=v[ix[b]]
                    w=.6**t
                    c=0 if sp==1 else 1
                    nn[j,c]+=w*n;xx[j,c]+=w*e
                    if t==0: nn[j,2+c]+=n;xx[j,2+c]+=e
                    if t==1: nn[j,4]+=n*(1 if c==0 else .5);xx[j,4]+=e*(1 if c==0 else .5)
        Z[r]=(xx/(nn+np.array([k for *_,k in K])[:,None])).ravel()
    sdv=np.sqrt((Z[yr>=2012]**2).mean(0));o={"cnt":Z/np.maximum(sdv,1e-6)}
    # the clubs: bats on the Opening Day roster (last two seasons' wOBA, pulled in), the club's runs last season
    wt=np.array([.69,.72,.88,1.25,1.58,2.03]);S=d[d.sp==1].groupby(["id","y"])[["BB","HBP","S","D","T","HR","PA"]].sum();Si={k:v for k,v in zip(S.index,S.values)}
    OP=json.load(open("opening.json"));OD=json.load(open("open2.json"))["od0"]+OP["od"];tm={};club={}
    isP=set(d[d.pos=="P"].id)
    for y,i,t,s in OD:
        club[(y,i)]=t
        if i in isP: continue
        n=w=0
        for q,f in((1,1),(2,.6)):
            v=Si.get((i,y-q))
            if v is not None: n+=f*v[6];w+=f*(v[:6]@wt)
        u=Si.get((i,y-1));pw=(u[6] if u is not None else 0)+20
        if s!="RM" and s!="D60": a=tm.setdefault((y,t),[0,0]);a[0]+=pw*(w+.31*300)/(n+300);a[1]+=pw
    tr=d[d.sp==1].groupby(["y","team"])[["R","PA"]].sum();tr["r"]=tr.R/tr.PA;tr=tr.r.to_dict();Z=np.zeros((R,2))
    my={};
    for (y,t),a in tm.items(): my.setdefault(y,[]).append(a[0]/a[1])
    for r,(i,y) in enumerate(zip(ro.id,ro.y)):
        t=club.get((y,i))
        if (y,t) in tm: Z[r,0]=(tm[(y,t)][0]/tm[(y,t)][1]-np.mean(my[y]))*100;Z[r,1]=(tr.get((y-1,t),.118)-.118)*100
    o["club"]=Z;return o
if __name__=="__main__":
    b=blocks3();B.update(b);pickle.dump(B,open("feat.pkl","wb"));print({k:(v.shape,np.abs(v).max(),np.isnan(v).sum()) for k,v in b.items()})
