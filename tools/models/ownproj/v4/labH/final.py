"""Hitters' rates for season y from what was public before its first game (2016-2026, walk-forward). Writes preds.pkl: {(id, y): {stat: rate}}.
Inputs in this folder: raw/ (MLB's season lines by level), people.json, ctx.json, opening.json, open2.json (fetch2.py), draft.json (getdraft.py), days.pkl (days.py),
and the site's stored season files. Stage 1 = s1.py's rate model with each minor league its own league and its clubs' surroundings taken out; stage 2 = ridges on what's left.
python3 final.py            fit everything (about 4 minutes, one process), then score 2018-22
python3 final.py look       the same, with 2023-26 printed too"""
import os
os.environ["OMP_NUM_THREADS"]="1";os.environ["OPENBLAS_NUM_THREADS"]="1"
import warnings;warnings.filterwarnings("ignore")
from ev import *
import sys,time
from base import load
import s1 as S
from scipy.optimize import minimize
LV=S.LV;NY=5;EC=["SO","BB","HBP","HR","S","D","T","PA","BIP","BIN"]
def build(g=.6,lgrel=True):
    d=load("hitting").copy();d["BIN"]=d.BIP-d.HR;p=load("pitching").copy();p["BIN"]=p.BIP-p.HR
    dh=d[d.pos!="P"];L=dh.groupby(["y","sp","lg"])[EC].sum();L0=dh.groupby(["y","sp"])[EC].sum()
    Lk={k:v for k,v in zip(L.index,L.values)};L0k={k:v for k,v in zip(L0.index,L0.values)}
    # club surroundings
    lm=d.groupby(["y","team"]).lg.agg(lambda s:s.mode().iloc[0] if len(s.mode()) else 0);sm=d.groupby(["y","team"]).sp.agg(lambda s:s.mode().iloc[0])
    T=(d.groupby(["y","team"])[EC].sum().add(p.groupby(["y","team"])[EC].sum(),fill_value=0));Tk={k:v for k,v in zip(T.index,T.values)}
    TL={}
    for (y,t),v in Tk.items():
        k=(y,t)
        if k in lm.index: TL.setdefault((y,lm[k]),np.zeros(len(EC)));TL[(y,lm[k])]+=v
    c7=S.COMP;ci=[EC.index(c) for c in c7];di=[EC.index(c7[c]) for c in c7];rt=lambda v:v[ci]/np.maximum(v[di],1)
    dev={k:np.log((rt(v)+1e-4)/(rt(TL[(k[0],lm[k])])+1e-4)) for k,v in Tk.items() if k in lm.index and v[EC.index("PA")]>3000 and sm[k]!=1}
    ro=S_ro(d);R=len(ro);A=np.zeros((R,NY,6,len(EC)));E=np.zeros((R,NY,6,7))
    rows={}
    for y,sp,i,t,lg,*v in d[["y","sp","id","team","lg"]+EC].itertuples(index=False): rows.setdefault((i,y),[]).append((LV.index(sp),sp,t,lg,np.array(v,float)))
    cache={}
    def pf(y,t):
        if (y,t) in cache: return cache[(y,t)]
        v=[dev[(y-k,t)] for k in range(3) if (y-k,t) in dev];r=np.exp(np.clip(g*np.mean(v,0)*len(v)/(len(v)+.7),-.6,.6)) if v and g else np.ones(7);cache[(y,t)]=r;return r
    for r,(i,y) in enumerate(zip(ro.id,ro.y)):
        for t in range(NY):
            for l,sp,tm,lg,v in rows.get((i,y-1-t),()):
                Lg=Lk[(y-1-t,sp,lg)] if (lgrel and sp!=1) else L0k[(y-1-t,sp)]
                A[r,t,l]+=v;E[r,t,l]+=v[ci]-v[di]*rt(Lg)*pf(y-1-t,tm)
    N={c:A[:,:,:,di[j]] for j,c in enumerate(c7)};X={c:E[:,:,:,j] for j,c in enumerate(c7)}
    lgy={y:rt(L0k[(y,1)]) for y in ro.y.unique()};Y={}
    for j,c in enumerate(c7):
        e=(ro[c]/ro[c7[c]].replace(0,np.nan));lg=ro.y.map(lambda y:lgy[y][j]);Y[c]=((e-lg).fillna(0).values,ro[c7[c]].fillna(0).values,lg.values)
    return ro,A,N,X,Y
def S_ro(d):
    from base import woba
    ro=d[(d.sp==1)&(d.y>=2008)&(d.pos!="P")&(d.PA>0)].reset_index(drop=True).copy();ro["w"]=0.
    for y in range(2015,2027): ro.loc[ro.y==y,"w"]=woba(ro[ro.y==y],y)
    ro["age"]=(ro.y-ro.by).fillna(27);return ro
def fit(c,ro,N,X,Y,last=2026,win=9):
    y,w,_=Y[c];age=ro.age.values;yr=ro.y.values;u=yr<2016;sc=np.sqrt(np.average(y[u]**2,weights=w[u]))*.6
    out=np.zeros(len(ro));p=S.P0.copy()
    for ty in range(2016,last+1):
        q=(yr<ty)&(yr>=ty-win);n,x,yy,ww,ag=N[c][q],X[c][q],y[q],w[q],age[q];wn=ww/ww.sum()
        f=lambda p:(wn*((S.pred(p,n,x,ag,sc)[0]-yy)/sc)**2).sum()+.0002*((p-S.P0)**2).sum()
        p=minimize(f,p,method="L-BFGS-B",options={"maxiter":60 if ty==2016 else 15}).x
        t=yr==ty;out[t]=S.pred(p,N[c][t],X[c][t],age[t],sc)[0]
        if ty==2016: u=yr<ty;out[u]=S.pred(p,N[c][u],X[c][u],age[u],sc)[0]
    return out

from base import load,PE
from s2 import HF,sc
CX=json.load(open("ctx.json"));DR={int(k):v for k,v in json.load(open("draft.json")).items()}
OP=json.load(open("opening.json"));O2=json.load(open("open2.json"));OP["sp"]=O2["sp0"]+OP["sp"];OP["od"]=O2["od0"]+OP["od"];DK,DY=pickle.load(open("days.pkl","rb"));dk={k:i for i,k in enumerate(DK)}
LVN=["mlb","aaa","aa","ap","a"]
def blocks(ro,A,O):
    R=len(ro);B={};yr=ro.y.values;ids=ro.id.values;age=ro.age.values;P=A[:,:,:,7]
    a=(age-27)/5;lp=np.log1p(P[:,0,0]/200);l3=np.log1p(P[:,:3,0].sum(1)/400);mi=np.log1p(P[:,:3,1:].sum((1,2))/400);m0=(P[:,:,0].sum(1)==0)*1.
    ht=[]
    for i in ids:
        try: f,n=PE[str(i)][1].replace('"',"").split("'");ht.append(int(f)*12+int(n or 0))
        except Exception: ht.append(73)
    ht=(np.array(ht)-73)/2.3;bh=[DR.get(i,{}).get("b") for i in ids];L=np.array([b=="L" for b in bh])*1.;Sw=np.array([b=="S" for b in bh])*1.
    car=np.log1p(P[:,:,0].sum(1)/1500)
    B["base"]=np.c_[lp,l3,mi,m0,np.log1p(P[:,0,1]/200),a,a*a,a*l3,a*mi,a*m0,ht,ht*m0,np.log1p(P[:,0,2]/200),np.log1p(P[:,0,3:].sum(1)/200),car,a*car,lp-l3]
    B["bats"]=np.c_[L,Sw,L*l3,Sw*l3]
    B["O"]=np.c_[tuple(O[c]/np.std(O[c][yr<2016]) for c in COMPS)]
    B["Om0"]=B["O"]*m0[:,None]
    use=[j for j,f in enumerate(HF) if f[:2]!="pk"];D=sc()["H"]
    for nm,lv in(("sc",(("mlb",1),("aaa",.5),("aa",.4),("ap",.3),("a",.25))),("scM",(("mlb",1),)),("scm",(("aaa",1),("aa",.8),("ap",.6),("a",.5)))):
        Z=np.zeros((R,len(use)));Wt=np.zeros_like(Z)
        for r,(i,y) in enumerate(zip(ids,yr)):
            for t in range(4):
                for l,dd in lv:
                    v=D.get((i,y-1-t,l))
                    if v is None: continue
                    x=v[1][use];q=~np.isnan(x);w=v[0]*.65**t*dd;Z[r,q]+=w*x[q];Wt[r,q]+=w
        B[nm]=Z/(Wt+200)
    Z=np.zeros((R,len(use)))
    for r,(i,y) in enumerate(zip(ids,yr)):
        v=D.get((i,y-1,"mlb"))
        if v is not None: x=v[1][use];q=~np.isnan(x);Z[r,q]=x[q]*v[0]/(v[0]+200)-B["scM"][r,q]
    B["scd"]=Z
    # day rows
    RT=[("f9whf","f9sw",60),("brwhf","brsw",50),("ofwhf","ofsw",50),("fuwhf","fusw",40),("f9wnum","f9wden",80),("brwnum","brwden",80),("ofwnum","ofwden",80),("gbp","gbh",50),("hr","bbe",60),("brfb","evfbn",30),("ibb","pa",200)]
    RC=[("k","pa",100),("bb","pa",150),("hr","bip",100),("whf","sw",150),("evfbs","evfbn",20),("evsum","evn",50),("osw","pit",300),("wnum","pa",200),("zcon","zsw",100),("bssum","bsn",60),("hh","bbe",50)]
    lg={};
    for (i,y,l),v in DY.items():
        g=lg.setdefault((y,l),[np.zeros(len(DK)),np.zeros(len(DK)),np.zeros(4),np.zeros(4),np.zeros(7)])
        for q in range(4): g[q]+=v[q]
        g[4][:6]+=v[4][:6]
    rt=lambda v,a,b:v[dk[a]]/max(v[dk[b]],1e-9)
    F=np.zeros((R,len(RT)+3));FW=np.zeros_like(F);RR=np.zeros((R,len(RC)));PL=np.zeros((R,3))
    for r,(i,y) in enumerate(zip(ids,yr)):
        sp=np.zeros(8)
        for t in range(3):
            for l,dd in zip(LVN,(1,.5,.4,.3,.25)):
                v=DY.get((i,y-1-t,l))
                if v is None: continue
                g=lg[(y-1-t,l)];w=.65**t*dd
                for j,(x,n,k) in enumerate(RT):
                    G=g[0]
                    if G[dk[n]]>100: F[r,j]+=w*(v[0][dk[x]]-v[0][dk[n]]*rt(G,x,n));FW[r,j]+=w*v[0][dk[n]]
                e=v[4];ge=g[4]
                if e[0]>=5 and ge[0]>20000:
                    j=len(RT);F[r,j]+=w*(e[1]-e[2]*ge[1]/ge[2]);FW[r,j]+=w*e[2]
                    sd=np.sqrt(max(e[4]/e[0]-(e[5]/e[0])**2,0));F[r,j+1]+=w*e[0]*(sd-14);FW[r,j+1]+=w*e[0]
                    F[r,j+2]+=w*min(e[0],100)*(e[6]-108);FW[r,j+2]+=w*min(e[0],100)
                sp[:4]+=w*v[2]+0;sp[4:]+=w*v[3]
                if t==0 and l in("mlb","aaa"):
                    for j,(x,n,k) in enumerate(RC):
                        nn=v[1][dk[n]]
                        if nn>0 and v[0][dk[n]]>0 and g[0][dk[n]]>100: RR[r,j]+=dd*((rt(v[1],x,n)-rt(g[1],x,n))-(rt(v[0],x,n)-rt(g[0],x,n)))*nn/(nn+k)
        s=sp[0]+sp[4]
        if s>0: PL[r]=(sp[0]/s-.28)*s/(s+200),0,0
    ks=np.array([k for *_,k in RT]+[30,60,60]);B["pt"]=F/(FW+ks);B["rec"]=RR;B["plat"]=PL[:,:1]
    # spring training
    S={};K=["plateAppearances","strikeOuts","baseOnBalls","homeRuns","hits","doubles","triples","stolenBases","runs","rbi","hitByPitch"]
    for y,g,i,t,pos,s in OP["sp"]:
        if g=="hitting": S[(y,i)]=S.get((y,i),0)+np.array([float(s.get(k) or 0) for k in K])
    Lg={};
    for (y,i),v in S.items(): Lg[y]=Lg.get(y,0)+v
    def sr(v):
        pa,so,bb,hr,h,d2,t3,sb,rr,rbi,hb=v;bip=max(pa-so-bb-hb,1e-9);return np.array([so/pa,bb/pa,hr/bip,(h-hr)/max(bip-hr,1e-9),(d2+t3)/bip,sb/pa])
    kk=np.array([60,100,100,300,200,100.]);few=1/(1+P[:,:3].sum((1,2))/800);fm=1/(1+P[:,:3,0].sum(1)/500)
    def tab(S,Lg,ys,dec):
        Z=np.zeros((R,7))
        for r,(i,y) in enumerate(zip(ids,yr)):
            n=0;x=np.zeros(6)
            for t in ys:
                v=S.get((y-t,i))
                if v is not None and v[0]>0: w=dec**(t-ys[0])*v[0];n+=w;x+=w*(sr(v)-sr(Lg[y-t]))
            if n: Z[r,:6]=x/(n+kk);Z[r,6]=n/50
        return Z
    z=tab(S,Lg,(0,),1);miss=np.array([(y,i) not in S for i,y in zip(ids,yr)])*1.
    B["spr"]=np.c_[z,miss];B["sprx"]=np.c_[z[:,:6]*few[:,None]*2,z[:,:6]*fm[:,None]*2,miss*fm];B["spr2"]=tab(S,Lg,(1,2,3),.7)
    for nm,key in(("win","win"),("post","post"),("ind","ind")):
        S2={};L2={}
        for y,g,i,t,l,s in O2[key]:
            v=np.array([float(s.get(k) or 0) for k in K])
            S2.setdefault((y,i),[]).append((l,v));L2[(y,l)]=L2.get((y,l),0)+v
        Z=np.zeros((R,7))
        for r,(i,y) in enumerate(zip(ids,yr)):
            n=0;x=np.zeros(6)
            for t in(1,2):
                for l,v in S2.get((y-t,i),()):
                    if v[0]>0: w=.6**(t-1)*v[0];n+=w;x+=w*(sr(v)-sr(L2[(y-t,l)]))
            if n: Z[r,:6]=x/(n+kk);Z[r,6]=n/50
        B[nm]=Z
    st={(y,i):(t,s) for y,i,t,s in OP["od"]};Z=np.zeros((R,8))
    for r,(i,y) in enumerate(zip(ids,yr)):
        
        s=st.get((y,i));c=s[1] if s else None;act=c=="A";il=bool(c) and c[0]=="D" and c[1:].isdigit();Z[r]=[act,c=="RM",il,s is None,act*m0[r],(c=="RM")*m0[r],(s is None)*m0[r],act*np.exp(-P[r,0,0]/150)]
    B["od"]=Z
    Z=np.zeros((R,7))
    for r,i in enumerate(ids):
        d=DR.get(i) or {};dr=[x for x in d.get("dr",[]) if not x[5]];us=d.get("c") in("USA","Canada","Puerto Rico")
        q=dr[-1] if dr else None;pk=np.log(q[1] if q and q[1] else 800);bo=np.log(float(q[2])) if q and q[2] and float(q[2])>0 else None
        g=1/(1+P[r,:,0].sum()/600)
        Z[r]=[us,(pk-5)/1.5 if q else 0,q is None,((pk-5)/1.5 if q else 0)*g,(q is None)*g,(bo-13) if bo else 0,((bo-13) if bo else 0)*g]
    B["dr"]=Z
    # his club this year
    T={(y,i):t for y,i,t,_ in CX["ro"]}
    return B

def blocks2(ro,N,X,Y,A,B):
    yr=ro.y.values
    R=len(ro);ids=ro.id.values;out={}
    # yearly rates, majors then minors
    Z=[]
    KK=dict(SO=100,BB=150,HBP=300,HR=150,S=400,D=300,T=400)
    for c in COMPS:
        k=KK[c];n,x=N[c],X[c];s=np.std(Y[c][0][Y[c][1]>200])
        for t in range(3): Z.append(x[:,t,0]/(n[:,t,0]+k)/s)
        for t in range(2): Z.append(x[:,t,1:].sum(1)/(n[:,t,1:].sum(1)+k)/s)
        Z.append(x[:,0,1]/(n[:,0,1]+k)/s);Z.append(x[:,:,0].sum(1)/(n[:,:,0].sum(1)+k)/s)
    out["yrs"]=np.array(Z).T
    # position from his latest season before this one (or this spring)
    d=load("hitting");L={}
    for y,i,p,pa in zip(d.y,d.id,d.pos,d.PA): L.setdefault((i,y),{}).setdefault(p,0);L[(i,y)][p]+=pa
    OP=json.load(open("opening.json"));SP={(y,i):p for y,g,i,t,p,s in OP["sp"] if g=="hitting"}
    G=["C","1B","2B","SS","3B","LF","CF","RF","DH"];Z=np.zeros((R,12));few=1/(1+A[:,:,0,7].sum(1)/600)
    for r,(i,y) in enumerate(zip(ids,yr)):
        p=None
        for t in(1,2,3):
            if (i,y-t) in L: p=max(L[(i,y-t)].items(),key=lambda z:z[1])[0];break
        p=p or SP.get((y,i))
        if p in("LF","RF","OF"): Z[r,5]=1
        elif p in G: Z[r,G.index(p)]=1
        Z[r,9]=(p in("C","SS","2B","CF"))*few[r];Z[r,10]=(p in("1B","LF","RF","DH","OF"))*few[r];Z[r,11]=(p=="C")*few[r]
    out["pos"]=Z
    # the order and starts last season
    LU={}
    for y in range(2015,2026):
        s=open(f"/home/user/seanvarg13.github.io/hist/lineups-{y}.js").read();i=s.index('"] = ')+5;LU[y]=json.loads(s[i:].strip().rstrip(";"))["p"]
    Z=np.zeros((R,7))
    for r,(i,y) in enumerate(zip(ids,yr)):
        v=(LU.get(y-1) or {}).get(str(i))
        if not v: continue
        g=v["gs"];sl=np.array(v["sl"]);n=sl.sum()
        if n: Z[r,0]=sl[2:5].sum()/(n+10);Z[r,1]=sl[6:].sum()/(n+10);Z[r,2]=sl[:2].sum()/(n+10)
        Z[r,3]=g/max(v["ar"],20);l=[q for q in v["last"]];Z[r,4]=np.mean([q>0 for q in l]) if l else 0;Z[r,5]=np.mean([1<q<=5 for q in l]) if l else 0
        a,b=v["vl"],v["vr"];Z[r,6]=(a[0]/(a[1]+5)-b[0]/(b[1]+5)) if b[1] and a[1] else 0
    out["lin"]=Z
    # interactions of age / record with the stage-1 rates
    ag=((ro.age.values-27)/5)[:,None];l3=B["base"][:,1:2];out["Oa"]=np.c_[B["O"]*ag,B["O"]*l3];return out

def SPD(ro):
    from s2 import HF;return SPDV['sc'][:,[f for f in HF if f[:2]!='pk'].index('spd')]
SPDV={}
def blocks3(ro):
    yr=ro.y.values
    d=load("hitting").copy();d["TOF"]=d.BB+d.HBP+d.S;d["ATT"]=d.SB+d.CS;d["XR"]=d.R-d.HR;d["XI"]=d.RBI-d.HR
    cs=["PA","TOF","ATT","SB","CS","R","RBI","XR","XI","G","HR"];ix={c:j for j,c in enumerate(cs)};n0=d[d.pos!="P"]
    L=n0.groupby(["y","sp","lg"])[cs].sum();Li={k:v for k,v in zip(L.index,L.values)};L1=n0.groupby(["y","sp"])[cs].sum();L1i={k:v for k,v in zip(L1.index,L1.values)}
    rows={}
    for t in d[["id","y","sp","lg"]+cs].itertuples(index=False): rows.setdefault((t[0],t[1]),[]).append((t[2],t[3],np.array(t[4:],float)))
    K=[("SB","TOF",25),("ATT","TOF",20),("SB","ATT",15),("R","PA",200),("RBI","PA",200),("XR","PA",200),("XI","PA",200),("SB","G",15),("PA","G",10)];R=len(ro);Z=np.zeros((R,len(K)*5))
    for r,(i,y) in enumerate(zip(ro.id,ro.y)):
        nn=np.zeros((len(K),5));xx=np.zeros_like(nn)
        for t in range(4):
            for sp,lg,v in rows.get((i,y-1-t),()):
                g=Li[(y-1-t,sp,lg)] if (y-1-t,sp,lg) in Li else L1i[(y-1-t,sp)];m1=L1i.get((y-1-t,1))
                for j,(a,b,k) in enumerate(K):
                    rt=g[ix[a]]/max(g[ix[b]],1);scal=1/rt if a in("SB","ATT") and b!="ATT" else 1.;e=(v[ix[a]]-v[ix[b]]*rt)*scal;n=v[ix[b]]
                    w=.6**t
                    c=0 if sp==1 else 1
                    nn[j,c]+=w*n;xx[j,c]+=w*e
                    if t==0: nn[j,2+c]+=n;xx[j,2+c]+=e
                    if t==1: nn[j,4]+=n*(1 if c==0 else .5);xx[j,4]+=e*(1 if c==0 else .5)
        Z[r]=(xx/(nn+np.array([k for *_,k in K])[:,None])).ravel()
    sdv=np.sqrt((Z[(yr>=2012)&(yr<2016)]**2).mean(0));o={"cnt":Z/np.maximum(sdv,1e-6)}
    pr=Z[:,35:37].sum(1);pg=Z[:,40:42].sum(1);sbt=Z[:,0]+.5*Z[:,1];spd=np.nan_to_num(SPD(ro));o["run"]=np.c_[sbt*pg,sbt.clip(0)**2,sbt*spd,spd.clip(0)**2,pr*(-pg).clip(0),spd*(-pg).clip(0)]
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


TY=range(2016,2027)
PM=dict.fromkeys(COMPS,.6);PM['SO']=1.       # how much of the change of parks to put in
def ridge(X,y,w,lam,fl,CL=5):
    sw=w/w.mean();mu=np.average(X,axis=0,weights=sw);ym=np.average(y,weights=sw);Xc=X-mu;sd=np.maximum(np.sqrt(np.average(Xc**2,axis=0,weights=sw)),fl);Z=(Xc/sd).clip(-CL,CL)
    b=np.linalg.solve((Z*sw[:,None]).T@Z+lam*np.eye(Z.shape[1]),(Z*sw[:,None]).T@(y-ym));return lambda Q:((Q-mu)/sd).clip(-CL,CL)@b+ym
def floor(Q,yr,y):                      # a column that hardly moved in training can't be blown up: half its spread since 2016 (before y)
    u=(yr>=2015)&(yr<y);return np.maximum(Q[u].std(0)*.5,1e-4)
def stage2(ro,O,Y,B,bl,lam,frm,ys,hl=None):
    yr=ro.y.values;Q=np.hstack([B[x] for x in bl]);out={c:O[c].copy() for c in COMPS}
    for y in ys:
        fl=floor(Q,yr,y);te=yr==y
        for c in COMPS:
            e,w,_=Y[c];tr=(yr<y)&(yr>=frm)&(w>0);out[c][te]=O[c][te]+ridge(Q[tr],(e-O[c])[tr],w[tr]*(.5**((y-yr[tr])/hl) if hl else 1),lam,fl)(Q[te])
    return out
ALL=["base","O","sc","spr","sprx","od","dr","pt","rec","bats","win","scM","pos","Oa"];STAT=["sc","scM","pt","rec"]
def rates(ro,O,Y,B,ys=TY):
    k1=stage2(ro,O,Y,B,ALL,1500,2009,ys)
    a=stage2(ro,O,Y,B,[x for x in ALL if x not in STAT],1500,2008,range(2009,2027));k2={c:k1[c].copy() for c in COMPS}
    z=stage2(ro,a,Y,B,["base","O","Oa","pos"]+STAT,1500,2016,[y for y in ys if y>2016])
    u=ro.y.values>2016
    for c in COMPS: k2[c][u]=z[c][u]
    return {c:(k1[c]+k2[c])/2 for c in COMPS},k1,k2,a
def counts(ro,O,K,B,ys=TY):
    from sklearn.ensemble import HistGradientBoostingRegressor as HGB
    yr=ro.y.values;PA=ro.PA.values.astype(float);TOF=(ro.BB+ro.HBP+ro.S).values.astype(float);num={"SB":ro.SB.values,"R":ro.R.values,"RBI":ro.RBI.values};den={"SB":TOF,"R":PA,"RBI":PA};out={}
    Q=np.hstack([np.c_[tuple(K[c]/np.std(O[c][yr<2016]) for c in COMPS)]]+[B[x] for x in("base","cnt","spr","od","sc","bats","pos","dr","club","lin","run")])
    for st in num:
        LG={y:num[st][yr==y].sum()/den[st][yr==y].sum() for y in np.unique(yr)};w=den[st];lg=np.array([LG[y] for y in yr]);y0=np.where(w>0,num[st]/np.maximum(w,1),0)/lg-1;p=np.zeros(len(ro))
        for y in ys:
            tr=(yr<y)&(yr>=2012)&(w>0);te=yr==y;q=ridge(Q[tr],y0[tr],w[tr],500 if st=="SB" else 2000,floor(Q,yr,y),10)(Q[te])
            if st!="R": q=(q+np.mean([HGB(max_iter=250,learning_rate=.04,max_leaf_nodes=5,min_samples_leaf=40,l2_regularization=20,max_features=.3,random_state=s,early_stopping=False).fit(Q[tr],y0[tr],sample_weight=w[tr]).predict(Q[te]) for s in range(3)],0))/2
            p[te]=np.maximum(LG[y-1]*(1+q),0)
        out[st]=p
    return out
def compile_(ro,K,Y):
    """rates on last season's league and last season's wOBA weights: nothing of season y's"""
    yr=ro.y.values;L={c:{y:Y[c][2][yr==y][0] for y in np.unique(yr)} for c in COMPS};k={c:np.maximum(K[c]+np.array([L[c].get(y-1,L[c][y]) for y in yr]),0) for c in COMPS}
    return {"wOBA":compose(k,(yr-1).clip(2015)),"SO":k["SO"],"BB":k["BB"],"HBP":k["HBP"],"HR":k["HR"],"BABIP":k["S"]+k["D"]+k["T"],"S":k["S"],"D":k["D"],"T":k["T"]}
def table(ro,P,ys,rv=("Steamer","ZiPS","OOPSY","ATC","The BAT X","Razzball")):
    act=actual(ro)
    for st in("wOBA","SO","BB","HR","BABIP","SB","R","RBI","HBP"):
        if st not in P: continue
        e=score(ro,act,P[st],st,ys);print(st.ljust(6),"ours".ljust(10),"%.1f"%np.mean(e),[round(v) for v in e])
        for s in rv:
            r=[riv(s,st,y) for y in ys]
            if not np.all(np.isnan(r)): print("       "+s.ljust(10),"%.1f"%np.nanmean(r),"(ours there %.1f)"%np.mean([a for a,b in zip(e,r) if b==b]),[round(v) if v==v else None for v in r])
def inputs():
    f="inputs.pkl"
    if os.path.exists(f): return pickle.load(open(f,"rb"))
    t0=time.time();ro,A,N,X,Y=build(.6,True);O={c:fit(c,ro,N,X,Y,2026) for c in COMPS};print("stage 1",round(time.time()-t0),flush=True)
    from s3 import extra
    E,en=extra("hitting",ro);yr=ro.y.values;L={c:{y:Y[c][2][yr==y][0] for y in np.unique(yr)} for c in COMPS}
    O1={}
    for c in COMPS:
        pk=(E[:,en.index("pn"+c)]-E[:,en.index("po"+c)])/20;lg=np.array([L[c].get(y-1,L[c][y]) for y in yr]);O1[c]=O[c]+PM[c]*(lg+O[c])*(np.exp(pk)-1)
    B=blocks(ro,A,O);B.update(blocks2(ro,N,X,Y,A,B));SPDV['sc']=B['sc'];B.update(blocks3(ro));print("features",round(time.time()-t0),flush=True);r=(ro,A,N,X,Y,O,O1,B);pickle.dump(r,open(f,"wb"));return r
if __name__=="__main__":
    t0=time.time();ro,A,N,X,Y,O,O1,B=inputs();K,k1,k2,a=rates(ro,O1,Y,B);P=compile_(ro,K,Y);P.update(counts(ro,O,k1,B));print("done",round(time.time()-t0))
    yr=ro.y.values;u=yr>=2016;pickle.dump({(int(i),int(y)):{s:float(P[s][j]) for s in P} for j,(i,y) in enumerate(zip(ro.id,ro.y)) if y>=2016},open("preds.pkl","wb"))
    print("== 2018, 2019, 2021, 2022");table(ro,P,SEL)
    if "look" in sys.argv: print("== 2023-26");table(ro,P,LOOK);print("== 2018-26 less 2020");table(ro,P,SEL+LOOK);print("== 2016-17");table(ro,P,[2016,2017])
