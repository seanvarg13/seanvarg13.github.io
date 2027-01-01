"""Playing time (PA, BF) and pitchers' SV/G, HLD/G, W/G, walk-forward: season Y from data public before its first game.
python3 final.py            fits both versions, writes preds.pkl {(id, year): {"od": {...}, "jan": {...}}} and prints 2018-22
python3 final.py look       also scores 2023-26 (each such run is a look: write it in LOOKS.txt)
Inputs: raw/ (season lines by level), people.json, sc.pkl, wh.json (rivals' scores), api/ (fetchT.py, fetchR.py, fetchD.py: MLB Stats API only)
"od" = the day before the season (rosters with status, spring lines); "jan" = mid-January (40-man of Jan 15, moves to then)"""
import os
os.makedirs("cache",exist_ok=True)
# every input for a season y from things public before its first game; ver "od" = the day before the season, "jan" = mid-January
import os
os.environ["OMP_NUM_THREADS"]="1";os.environ["OPENBLAS_NUM_THREADS"]="1"
import json,pickle,re,sys,numpy as np,pandas as pd
from base import load,woba
RD=lambda f:json.load(open(f"api/{f}.json")) if os.path.exists(f"api/{f}.json") else []
OD={2007:"04-01",2008:"03-30",2009:"04-05",2010:"04-04",2011:"03-31",2012:"04-04",2013:"03-31",2014:"03-30",2015:"04-05",2016:"04-03",2017:"04-02",2018:"03-29",2019:"03-28",2020:"07-23",2021:"04-01",2022:"04-07",2023:"03-30",2024:"03-28",2025:"03-27",2026:"03-25",2027:"04-01"}
SC={2020:2.7};LG=[1,11,12,13,14,16]
f0=lambda s,k:float(s.get(k) or 0)
def stc(c):
    if not c: return 0
    return {"A":1,"RM":2,"D60":5}.get(c,4 if c[0]=="D" and c!="DEC" else 0)
KW=[("tj","tommy john|ucl|ulnar collateral|elbow surg|elbow reconstr"),("arm","shoulder|elbow|forearm|lat |flexor|bicep|tricep|rotator|labrum"),("surg","surgery|recover|torn|tear|fracture|broken"),("leg","hamstring|quad|calf|groin|oblique|knee|ankle|back|hip|achilles|foot")]
def grp(rows,keys):
    o={}
    for i,t,p,s in rows:
        v=np.array([f0(s,k) for k in keys]);o[i]=o[i]+v if i in o else v
    return o
def team_last(rows,k):
    b={}
    for i,t,p,s in rows:
        b.setdefault(i,[]).append((f0(s,k),t))
    return b
POS=["C","1B","2B","3B","SS","LF","CF","RF","DH"]
def talent(gr,d):
    """shrunk past rates with each level's league taken out and a fixed cost a level down; sums of three years"""
    CO={"hitting":["SO","BB","HR","H","D"],"pitching":["SO","BB","HR","H","ER"]}[gr]
    isp=(d.pos=="P")==(gr=="pitching");L=d[isp].groupby(["y","sp"])[CO+["PA"]].sum();L={k:v[:-1]/v[-1] for k,v in zip(L.index,L.values)}
    g=d.groupby(["id","y","sp"])[CO+["PA"]].sum();G={k:v for k,v in zip(g.index,g.values)};DN={1:0,11:1,12:2,13:3,14:4,16:5}
    off=np.array([.02,-.008,-.005,-.018,-.004]) if gr=="hitting" else np.array([-.022,.009,.005,.014,.018])
    def f(i,y):
        n=0;x=np.zeros(5);n1=0
        for t in range(4):
            for s in LG:
                v=G.get((i,y-1-t,s));l=L.get((y-1-t,s))
                if v is None or l is None or v[-1]==0: continue
                w=.65**t*(1 if s==1 else .6**DN[s]**.5)*v[-1]*SC.get(y-1-t,1)**.5;x+=w*(v[:-1]/v[-1]-l+off*DN[s]);n+=w
                if s==1:n1+=w
        # a man without a record is under the average
        pr=off*1.5;return np.r_[(x+150*pr)/(n+150),n1]
    return f
def build(gr,ver):
    fn=f"cache/feat-{gr}-{ver}.pkl"
    if os.path.exists(fn): return pickle.load(open(fn,"rb"))
    PIT=gr=="pitching";d=load(gr);d=d[d.pos.eq("P")==PIT] if PIT else d[d.pos!="P"]
    dall=d;m=d[d.sp==1];KS=["PA","G","GS","OUTS","SV","HLD","W"] if PIT else ["PA","G","SB","AB"]
    g=d.groupby(["id","y","sp"])[KS].sum();G={k:v for k,v in zip(g.index,g.values)}
    mt=m.groupby(["id","y","team"]).PA.sum();MT={}
    for (i,y,t),n in mt.items(): MT.setdefault((i,y),[]).append((n,t))
    tal=talent(gr,d);by=d.groupby("id").by.first().to_dict();ppl=json.load(open("people.json"))
    first={};
    for (i,y,s) in G:
        if s==1: first[i]=min(first.get(i,9999),y)
    out=[]
    TX={}
    for y in range(2009,2027):
        for mo in range(1,13):
            for r in RD(f"tx-{y}-{mo:02d}"):
                if r[3] and r[0]: TX.setdefault(r[3],[]).append((r[0],r[2],r[5] or "",r[4]))
    for v in TX.values(): v.sort(key=lambda r:r[0])
    LK=["gamesPlayed","gamesStarted","saves","holds","gamesFinished","battersFaced","outs","strikeOuts","baseOnBalls"] if PIT else ["gamesPlayed","plateAppearances","atBats","strikeOuts","baseOnBalls","homeRuns","hits","totalBases"]
    for y in range(2010,2028):
        if y==2027 and ver=="od": continue
        rosj={r[0]:(r[1],r[2],r[3]) for r in RD(f"rjan-{y}")};roso={r[0]:(r[1],r[2],r[3]) for r in RD(f"rod-{y}")} if ver=="od" else {}
        ros=roso if ver=="od" else rosj
        ends=[{r[0]:stc(r[2]) for r in RD(f"rend-{y-k}")} for k in(1,2,3)];jul=[{r[0]:stc(r[2]) for r in RD(f"rjul-{y-k}")} for k in(1,2)];odp={r[0]:stc(r[2]) for r in RD(f"rod-{y-1}")}
        l30=grp(RD(f"l30-{y-1}-{gr}"),LK);l75=grp(RD(f"l75-{y-1}-{gr}"),LK)
        sp=grp(RD(f"spr-{y}-{gr}"),LK) if ver=="od" else {};s14=grp(RD(f"spl-{y}-{gr}"),LK) if ver=="od" else {}
        spt=team_last(RD(f"spr-{y}-{gr}"),"battersFaced" if PIT else "plateAppearances") if ver=="od" else {}
        cut=f"{y}-{OD[y]}" if ver=="od" else f"{y}-01-15"
        ltm=team_last(RD(f"l30-{y-1}-{gr}"),"battersFaced" if PIT else "plateAppearances")
        fld=[{},{},{}]
        for k in range(3):
            for i,t,p,s in RD(f"fld-{y-1-k}"):
                if p in POS or p=="P": a=fld[k].setdefault(i,{});a[p]=a.get(p,0)+f0(s,"gamesStarted")*SC.get(y-1-k,1)
        isPp=lambda p:p in("P","SP","RP","CP","TWP")
        S={i for i,(t,c,p) in ros.items() if isPp(p)==PIT}
        S|={i for (i,yy,s) in G if s==1 and yy in(y-1,y)}
        if ver=="od": S|={i for i,t,p,s in RD(f"spr-{y}-{gr}") if (p=="P")==PIT and f0(s,"gamesPlayed")>=3 and (i in by)}
        posd=d[d.y<y].sort_values("y").groupby("id").pos.last().to_dict()
        for i in S:
            e={"id":i,"y":y}
            a=G.get((i,y,1));sc=1
            e["PA"]=a[0] if a is not None else 0.
            e["G"]=a[1] if a is not None else 0.
            if PIT:
                for k,j in(("GS",2),("OUTS",3),("SV",4),("HLD",5),("W",6)): e["t"+k]=a[j] if a is not None else 0.
            e["x_age"]=y-by[i] if by.get(i)==by.get(i) and by.get(i) else 26
            r=ros.get(i);e["team"]=r[0] if r else None;e["x_st"]=stc(r[1]) if r else 0
            if ver=="od":
                e["x_stj"]=1 if i in rosj else 0
                if r is None and i in spt: e["team"]=max((n,t or 0) for n,t in spt[i])[1]
            last=max(MT[(i,y-1)])[1] if (i,y-1) in MT else None
            if ltm.get(i): last=max((n,t or 0) for n,t in ltm[i])[1] or last
            e["lteam"]=last;e["x_moved"]=(-1 if last is None else 0 if e["team"] is None else float(last!=e["team"])+1)
            for k in range(3): e[f"x_end{k+1}"]=ends[k].get(i,-1)
            for k in range(2): e[f"x_jul{k+1}"]=jul[k].get(i,-1)
            e["x_odp"]=odp.get(i,-1)
            e["x_exp"]=y-first[i] if i in first and first[i]<y else -1
            P=ppl.get(str(i));e["x_draft"]=(y-P[7]) if P and P[7] else -1
            e["x_deb"]=(y-int(P[6][:4])) if P and P[6] and int(P[6][:4])<y else -1
            for k in range(1,5 if PIT else 5):
                v=G.get((i,y-k,1));f=SC.get(y-k,1)
                for j,c in enumerate(KS):
                    if c in("PA","G","GS","SV","HLD") and not(c=="G" and k>3): e[f"x_{c}{k}"]=(v[j]*f if v is not None else 0)
            pa=[e[f"x_PA{k}"] for k in(1,2,3,4)];e["x_wPA"]=.5*pa[0]+.3*pa[1]+.2*pa[2];e["x_mxPA"]=max(pa[:3])
            if y-1==2021 or y-1==2020: pass
            for k in(1,2):
                w=[G.get((i,y-k,s)) for s in(11,12,13,14,16)]
                e[f"x_aaa{k}"]=w[0][0] if w[0] is not None else 0;e[f"x_aa{k}"]=w[1][0] if w[1] is not None else 0;e[f"x_low{k}"]=sum(q[0] for q in w[2:] if q is not None)
                if PIT:
                    q=[z for z in w if z is not None];e[f"x_mgs{k}"]=sum(z[2] for z in q)/max(1,sum(z[1] for z in q)) if q else -.1;e[f"x_msv{k}"]=sum(z[4] for z in q)/max(1,sum(z[1] for z in q)) if q else -.1
            T=tal(i,y)
            for n,v in zip(["so","bb","hr","h","xx"],T): e["x_t"+n]=v
            e["x_tn"]=T[-1]
            if PIT: e["x_tal"]=-(.3*-T[0]+.33*T[1]+1.3*T[2]+.2*T[3]+.5*T[4])   # higher is better
            else: e["x_tal"]=.7*T[1]+.9*T[3]+.35*T[4]+1.1*T[2]
            z=np.zeros(len(LK));a3=l30.get(i,z);a7=l75.get(i,z);f=2. if y-1==2020 else 1.
            if PIT:
                e.update(x_l3g=a3[0]*f,x_l3gs=a3[1]*f,x_l3sv=a3[2]*f,x_l3h=a3[3]*f,x_l3gf=a3[4]*f,x_l3bf=a3[5]*f,x_l7sv=a7[2]*f,x_l7bf=a7[5]*f,x_l7gs=a7[1]*f,x_l7h=a7[3]*f)
                for k in(1,2): 
                    v=G.get((i,y-k,1));e[f"x_sh{k}"]=v[2]/v[1] if v is not None and v[1] else e[f"x_mgs{k}"] ;e[f"x_bfg{k}"]=v[0]/v[1] if v is not None and v[1] else -1;e[f"x_svg{k}"]=v[4]/(v[1]+5) if v is not None else 0;e[f"x_hdg{k}"]=v[5]/(v[1]+5) if v is not None else 0;e[f"x_wg{k}"]=v[6]/(v[1]+10) if v is not None else 0
                cs=sum((G.get((i,yy,1),np.zeros(7))[4]*SC.get(yy,1)) for yy in range(y-8,y));cg=sum((G.get((i,yy,1),np.zeros(7))[1]*SC.get(yy,1)) for yy in range(y-8,y));e["x_csv"]=cs;e["x_csvg"]=cs/(cg+20);e["x_cbf"]=sum((G.get((i,yy,1),np.zeros(7))[0]*SC.get(yy,1)) for yy in range(y-8,y))
            else:
                e.update(x_l3g=a3[0]*f,x_l3pa=a3[1]*f,x_l7pa=a7[1]*f,x_l7g=a7[0]*f)
                e["x_pag1"]=e["x_PA1"]/e["x_G1"] if e["x_G1"] else -1;e["x_cpa"]=sum((G.get((i,yy,1),np.zeros(4))[0]*SC.get(yy,1)) for yy in range(y-8,y))
                w={p:sum(.6**k*fld[k].get(i,{}).get(p,0) for k in range(3)) for p in POS};tt=sum(w.values())
                e["gs"]=w
                pp=posd.get(i) or (r[2] if r else None)
                if tt<10 and pp in POS: w[pp]+=10
                elif tt<10 and pp in("OF",): 
                    for p in("LF","CF","RF"): w[p]+=3
                elif tt<10 and pp in("IF","UT"):
                    for p in("2B","3B","SS"): w[p]+=3
                tt=sum(w.values())+1e-9;
                for p in POS: e["x_p"+p]=w[p]/tt
                e["x_gs1"]=sum(fld[0].get(i,{}).values());e["x_gs2"]=sum(fld[1].get(i,{}).values())
                e["x_sb"]=sum(.6**k*(G.get((i,y-1-k,1),np.zeros(4))[2]) for k in range(3))
            if ver=="od":
                s=sp.get(i,z);q=s14.get(i,z)
                if y==2020: q=s*0-1
                if PIT:
                    e.update(x_sg=s[0],x_sgs=s[1],x_ssv=s[2],x_shd=s[3],x_sgf=s[4],x_sbf=s[5],x_sout=s[6],x_sog=s[6]/s[0] if s[0] else -1,x_skbb=(s[7]-s[8])/(s[5]+30),x_qg=q[0],x_qgs=q[1],x_qbf=q[5],x_qog=q[6]/q[0] if q[0]>0 else -1,x_qsv=q[2],x_qgf=q[4])
                else: e.update(x_sg=s[0],x_spa=s[1],x_sk=(s[3]-.22*s[1])/(s[1]+30),x_sops=(s[7]+s[4]-.45*s[1])/(s[1]+40),x_shr=s[5],x_qg=q[0],x_qpa=q[1],x_spg=s[1]/s[0] if s[0] else -1)
            # the winter's moves and injuries as MLB wrote them
            inj=[0]*4;place="";n60=ilp=0;sgn=mil=0;src=opt=des=0
            for dt,c,tx,to in TX.get(i,[]):
                if dt>cut: break
                if dt<f"{y-1}-03-15": continue
                l=tx.lower()
                if "injured list" in l or "disabled list" in l:
                    if "placed" in l or "transferred" in l:
                        ilp+=1;n60+="60-day" in l;place=dt
                        if dt>=f"{y}-01-01" or dt>=f"{y-1}-07-01":
                            for k,(n,p) in enumerate(KW): inj[k]=max(inj[k],1+(dt>=f"{y}-01-01")) if re.search(p,l) else inj[k]
                if dt>=f"{y-1}-10-15":
                    if c in("SFA","SGN") :
                        if "minor league" in l: mil=1
                        elif "signed" in l: sgn=1
                    if c=="DES": des=1
                    if c=="OPT": opt=1;od=dt
                elif c=="OPT": src+=1
            for (n,_),v in zip(KW,inj): e["x_i"+n]=v
            e["x_ilp"]=ilp;e["x_60"]=n60;e["x_sgn"]=sgn;e["x_mil"]=mil;e["x_des"]=des;e["x_opt"]=opt;e["x_srco"]=src;e["x_pld"]=(pd.Timestamp(cut)-pd.Timestamp(place)).days if place else 999
            if opt and ver=="od": e["x_optd"]=(pd.Timestamp(cut)-pd.Timestamp(od)).days
            else: e["x_optd"]=-1
            out.append(e)
    r=pd.DataFrame(out);r.to_pickle("tmp.pkl") if 0 else None;pickle.dump(r,open(fn,"wb"));return r

from sklearn.ensemble import HistGradientBoostingRegressor as HGB, ExtraTreesRegressor as ET
import warnings;warnings.filterwarnings("ignore")
RV=json.load(open("wh.json"))
def riv(pt,st,ys):
    o={}
    for s in("Steamer","Razzball","ATC","The BAT","Depth Charts","OOPSY"):
        v=[r["wla_rmse"] for y in ys for r in RV[str(y)] if r["system"]==s and r["player_type"]==pt and r["stat"]==st]
        if v: o[s]=(round(np.mean(v),4 if "/" in st else 1),len(v))
    return o
def sc2(y): return np.where(y==2020,2.7,1.)
def hgb(X,y,w,T,n=3,it=250,lr=.03,lf=8,ms=30,l2=20,mf=.25,loss="squared_error"):
    return np.mean([HGB(loss=loss,max_iter=it,learning_rate=lr,max_leaf_nodes=lf,min_samples_leaf=ms,l2_regularization=l2,max_features=mf,random_state=s).fit(X,y,sample_weight=w).predict(T) for s in range(n)],0)
def et(X,y,w,T,n=250,ms=4,mf=.35): return ET(n,min_samples_leaf=ms,max_features=mf,random_state=0).fit(np.nan_to_num(X,nan=-1),y,sample_weight=w).predict(np.nan_to_num(T,nan=-1))
def ridge(X,y,w,T,lam=300):
    X=np.nan_to_num(X,nan=0);T=np.nan_to_num(T,nan=0);lo,hi=np.percentile(X,[1,99],0);f=lambda Z:np.clip(Z,lo,hi);X=f(X);T=f(T);w=w/w.mean()
    mu=np.average(X,0,weights=w);sd=X.std(0)+1e-6;Z=(X-mu)/sd;ym=np.average(y,weights=w);b=np.linalg.solve((Z*w[:,None]).T@Z+lam*np.eye(Z.shape[1]),(Z*w[:,None]).T@(y-ym));return ((T-mu)/sd)@b+ym
def rm(a,p): return np.sqrt(np.mean((a-p)**2))

# stage 1: everybody on a club, cross-fitted by season within the seasons before Y; gives each man's teammates' expected time and saves
def known(r): return (r.team.notna()|(r.x_G1>0)|(r.get("x_sg",0)>=3)).values
def stage1(gr,ver):
    fn=f"cache/s1-{gr}-{ver}.pkl"
    if os.path.exists(fn): return pickle.load(open(fn,"rb"))
    r=build(gr,ver);c=[k for k in r if k[:2]=="x_"];X=r[c].values.astype(float);y=r.y.values;kn=known(r);out={}
    G=r.G.values;T={"U":(r.PA.values*sc2(y),np.where(y==2020,.4,1.)*kn)}
    if gr=="pitching":
        g=np.maximum(G,1)
        T["S"]=(r.tSV.values/g,r.G.values*1.);T["H"]=(r.tHLD.values/g,r.G.values*1.);T["Q"]=(r.tGS.values/g,np.minimum(r.G.values,30)*1.)
    for Y in range(2018,2028):
        if not (y==Y).any(): continue
        o={}
        for k,(t,w) in T.items():
            p=np.full(len(r),np.nan)
            for b in range(5):
                te=(y<Y)&(y%4==b) if b<4 else y==Y;tr=(y<Y)&~te&(w>0);p[te]=hgb(X[tr],t[tr],w[tr],X[te],2,150,.05)
            o[k]=p
        out[Y]=o;print(gr,ver,Y,flush=True)
    pickle.dump(out,open(fn,"wb"));return out

def rk(v): return (-v).argsort().argsort()
def teamf(gr,ver,Y):
    """team context for every row of seasons <=Y from stage-1 numbers made without that row's season"""
    fn=f"cache/tf-{gr}-{ver}-{Y}.pkl"
    if os.path.exists(fn): return pickle.load(open(fn,"rb"))
    r=build(gr,ver);S=stage1(gr,ver)[Y];y=r.y.values;kn=known(r);n=len(r);U=np.clip(np.nan_to_num(S["U"]),0,None);F={}
    inj=np.isin(r.x_st.values,[4,5]);tal=r.x_tal.values
    def put(k): F[k]=np.full(n,np.nan);return F[k]
    if gr=="hitting":
        ps=r[["x_p"+p for p in POS]].values;cols=[put(k) for k in("U","tsum","comp","compb","rt","rp","ninj","injm","talr","cmax","sumr","nact")]
    else: 
        V,H,Q=[np.nan_to_num(S[k]) for k in "SHQ"];cols=[put(k) for k in("U","V","H","Q","tsumS","tsumR","rS","rR","rV","vmax","vsum","vgap","hsum","rH","injS","ninj","l3lead","l3oth","l3own","csvmax","tV","teamW","talr","vinj","r5")]
        l3=r.x_l3sv.values;cs=r.x_csvg.values
    ix={}
    for j,(yy,t,k) in enumerate(zip(y,r.team,kn)):
        if yy<=Y and k and t is not None and t==t: ix.setdefault((yy,t),[]).append(j)
    for (yy,t),J in ix.items():
        J=np.array(J);u=U[J]
        if gr=="hitting":
            p=ps[J];cl=p*[1,1,1,1,1,1,1,1,1];L=(u[:,None]*cl).sum(0);own=u[:,None]*cl;C=(cl*(L-own)).sum(1)
            al=p@np.array([[.0 if a!=b else 1 for b in POS] for a in POS]);D=p@p.T;np.fill_diagonal(D,0);b=u[None]>u[:,None]
            Cb=(D*b*u[None]).sum(1);ij=inj[J]
            res=[u,np.full(len(J),u.sum()),C,Cb,rk(u),(D*b).sum(1),np.full(len(J),ij.sum()),(D*(ij*r.x_wPA.values[J])[None]).sum(1),rk(tal[J]),(D*u[None]).max(1),u/u.sum()*6200,np.full(len(J),(r.x_st.values[J]==1).sum())]
        else:
            q=np.clip(Q[J],0,1);v=V[J];h=H[J];sp=q>.5;ij=inj[J];us=u*q;ur=u*(1-q)
            vo=np.array([np.max(np.delete(v,a)) if len(v)>1 else 0 for a in range(len(J))]);lo=np.array([np.max(np.delete(l3[J],a)) if len(J)>1 else 0 for a in range(len(J))]);co=np.array([np.max(np.delete(cs[J],a)) if len(J)>1 else 0 for a in range(len(J))])
            o=np.ones(len(J));res=[u,v,h,q,o*us.sum(),o*ur.sum(),rk(us),rk(ur),rk(v),vo,o*v.sum(),v-vo,o*h.sum(),rk(h),o*(r.x_wPA.values[J]*ij*q).sum(),o*ij.sum(),o*l3[J].max(),lo,l3[J]/(l3[J].sum()+2),co,v/(v.sum()+.1),o*(tal[J]*u).sum()/max(u.sum(),1),rk(tal[J]),o*(v*ij).sum(),us-np.sort(us)[::-1][min(4,len(us)-1)]]
        for cc,vv in zip(cols,res): cc[J]=vv
    o=pd.DataFrame(F).add_prefix("t_");pickle.dump(o,open(fn,"wb"));return o
# the club's runs last season and its hitters' talent: wins and holds follow the club
def club(ver):
    fn=f"cache/club-{ver}.pkl"
    if os.path.exists(fn): return pickle.load(open(fn,"rb"))
    o={}
    for gr in("hitting","pitching"):
        r=build(gr,ver);k=known(r)&r.team.notna().values;q=r[k];w=q.x_wPA.values+40
        q=q.assign(w=w,z=w*q.x_tal)
        for (y,t),g in q.groupby(["y","team"]): o[(gr,y,t)]=g.z.sum()/g.w.sum()
    d=load("pitching");d=d[d.sp==1].groupby(["y","team"])[["W","G","R","SV","HLD","GS"]].sum();W={k:v for k,v in zip(d.index,d.values)}
    pickle.dump((o,W),open(fn,"wb"));return o,W
def extra(r,ver):
    o,W=club(ver);a=[]
    for y,t in zip(r.y,r.team):
        v=W.get((y-1,t));v2=W.get((y-2,t));a.append([o.get(("hitting",y,t),np.nan),o.get(("pitching",y,t),np.nan)]+([v[0]/v[5],v[2]/v[5],v[3]/v[5],v[4]/v[5]] if v is not None and v[5] else [np.nan]*4)+([v2[0]/v2[5]] if v2 is not None and v2[5] else [np.nan]))
    return np.array(a,float)

# who closes: one softmax a club over everybody on it, fitted to each man's share of the club's saves; cross-fitted by season
from scipy.optimize import minimize
def clf(ver):
    """design matrix for the softmax"""
    r=build("pitching",ver);g=lambda k:r[k].values.astype(float) if k in r else np.zeros(len(r));L=np.log1p
    st=g("x_st");il=np.isin(st,[4,5])*1.;d60=(st==5)*1.;rm_=(st==2)*1.;no=(st==0)*1.;mv=(g("x_moved")>=2)*1.
    sv1=L(g("x_SV1"));cs=L(g("x_csv"));l3=L(g("x_l3sv"));F=[sv1,L(g("x_SV2")),L(g("x_SV3")),cs,g("x_csvg"),l3,L(g("x_l7sv")),g("x_svg1"),g("x_svg2"),L(g("x_HLD1")),g("x_hdg1"),L(g("x_l3h")),L(g("x_l3gf")),g("x_tal"),g("x_tso"),g("x_tbb"),g("x_sh1"),g("x_sh2"),L(g("x_G1")),L(g("x_wPA")),g("x_age")/10,(g("x_age")/10)**2,
       il,d60,rm_,no,il*sv1,rm_*sv1,d60*sv1,il*cs,mv,mv*sv1,mv*cs,mv*l3,g("x_sgn"),g("x_sgn")*cs,g("x_mil"),g("x_mil")*cs,L(g("x_ssv")),L(g("x_sgf")),g("x_sgs"),L(g("x_sg")),np.maximum(g("x_sog"),0),L(g("x_qgf")*(g("x_qgf")>0)),L(np.maximum(g("x_qsv"),0)),g("x_skbb"),g("x_msv1"),g("x_mgs1"),(g("x_end1")>=4)*1.,(g("x_end1")>=4)*sv1,g("x_exp")/10,l3*g("x_tal"),sv1*g("x_tal"),l3*sv1,np.minimum(g("x_pld"),400)/100]
    X=np.nan_to_num(np.array(F).T)
    for a in("fbv","whf","siera"): pass
    return r,X
def groups(r,y,ok):
    d={}
    for j,(yy,t,k) in enumerate(zip(y,r.team,ok)):
        if k and t is not None and t==t: d.setdefault((yy,t),[]).append(j)
    return d
def fitcl(X,Yt,gid,lam,H=0,seed=0,wt=None):
    """rows sorted by club id gid (0..n-1)"""
    n=gid.max()+1;p=X.shape[1];rs=np.random.RandomState(seed);wt=np.ones(n) if wt is None else wt
    def unp(t):
        b=t[:p]
        if H: return b,t[p:p+p*H].reshape(p,H),t[p+p*H:]
        return b,None,None
    def f(t):
        b,W,v=unp(t);s=X@b
        if H: h=np.tanh(X@W);s=s+h@v
        m=np.maximum.reduceat(s,np.r_[0,np.flatnonzero(np.diff(gid))+1]);e=np.exp(s-m[gid]);Z=np.bincount(gid,e);q=e/Z[gid]
        l=-(wt[gid]*Yt*(np.log(q+1e-12))).sum()+.5*lam*(b@b);g=wt[gid]*(q*np.bincount(gid,Yt)[gid]-Yt);G=X.T@g+lam*b
        if H:
            l+=.5*lam*((W**2).sum()+v@v);gv=h.T@g+lam*v;gW=X.T@((g[:,None]*(1-h**2))*v[None])+lam*W;G=np.r_[G,gW.ravel(),gv]
        return l,G
    t0=np.r_[np.zeros(p),rs.normal(0,.1,p*H+H)] if H else np.zeros(p)
    t=minimize(f,t0,jac=True,method="L-BFGS-B",options=dict(maxiter=300)).x;b,W,v=unp(t)
    return (lambda Q:Q@b+np.tanh(Q@W)@v) if H else (lambda Q:Q@b)
def shares(ver,col="tSV",H=0,lam=3.,Y=2018,X=None,r=None,seeds=1):
    y=r.y.values;k=known(r);ix=groups(r,y,k&(y<=Y));keys=list(ix);J=np.concatenate([ix[a] for a in keys]);gid=np.repeat(np.arange(len(keys)),[len(ix[a]) for a in keys]);gy=np.array([a[0] for a in keys])
    sv=np.nan_to_num(r[col].values)[J];tot=np.bincount(gid,sv);Yt=sv/np.maximum(tot,1)[gid];mu=X[J].mean(0);sd=X[J].std(0)+1e-6;Z=np.clip((X-mu)/sd,-5,5);o=np.full(len(r),np.nan)
    for b in range(5):
        te=(gy<Y)&(gy%4==b) if b<4 else gy==Y;tr=(gy<Y)&~te
        if not te.any(): continue
        q=tr[gid];_,g2=np.unique(gid[q],return_inverse=True);s=0
        for sd_ in range(seeds):
            f=fitcl(Z[J[q]],Yt[q],g2,lam,H,sd_);qq=te[gid];s_=f(Z[J[qq]]);gg=gid[qq];m=np.full(len(keys),-1e9);np.maximum.at(m,gg,s_);e=np.exp(s_-m[gg]);s=s+e/np.bincount(gg,e,minlength=len(keys))[gg]
        o[J[qq]]=s/seeds
    return o

def wr(a,p,w): e=(p-np.average(p,weights=w))-(a-np.average(a,weights=w));return np.sqrt(np.average(e**2,weights=w))
def shf(ver,Y):
    fn=f"cache/sh-{ver}-{Y}.pkl"
    if os.path.exists(fn): return pickle.load(open(fn,"rb"))
    r,X=clf(ver);o={}
    a=shares(ver,"tSV",4,15.,Y,X,r,4);b=shares(ver,"tSV",0,15.,Y,X,r);h=shares(ver,"tHLD",0,15.,Y,X,r);s=(a+b)/2
    y=r.y.values;k=known(r)&(y<=Y);ix=groups(r,y,k);mx=np.full(len(r),np.nan);rr=mx.copy()
    for J in ix.values():
        J=np.array(J);v=np.nan_to_num(s[J]);z=np.sort(v)[::-1];mx[J]=np.where(v==z[0],z[1] if len(z)>1 else 0,z[0]);rr[J]=rk(v)
    G0=np.clip(np.nan_to_num(stage1("pitching",ver)[Y]["U"])/4.3,20,62)
    o=pd.DataFrame({"h_s":s,"h_h":h,"h_mx":mx,"h_r":rr,"h_c":np.nan_to_num(s)*40/G0,"h_hc":np.nan_to_num(h)*80/G0});pickle.dump(o,open(fn,"wb"));return o

HF=["ev","ev90","maxev","hh","brl","ss","evfb","evld","evgb","whf","zcon","ocon","osw","zsw","strk","swing","gb","ld","pu","fb","pullp","oppo","pull","spd","bs","sba","k","bb","babip","mixw","woba","pkhr","pkbab","pkk","pkbb","fcon","zsn"]
PF=["whf","strk","gb","pu","k","bb","swstr","csw","foul","cstr","zone","osw","swing","zcon","fbv","ext","ev","hh","brl","fstrk","b3strk","s2whf","evfb","evld","evgb","xstrk","xwhfa","xosw","swhf","sbb","pwhf","pbb","sloc","pitch","siera","era"]
def ped(r,gr):
    """draft pick and last year's measured speed and contact (radar and ball tracking; nothing from a trained model)"""
    fn="ped-draft.pkl";D={}
    for yy in range(1998,2027):
        for i,pk,b,_ in RD(f"draft-{yy}"):
            if pk: D.setdefault(i,[]).append((yy,pk))
    sc=pickle.load(open("sc.pkl","rb"))["P" if gr=="pitching" else "H"];ks=["fbv","whf","gb","k","bb"] if gr=="pitching" else ["ev90","brl","spd","whf","k"];js=[(PF if gr=="pitching" else HF).index(k) for k in ks];o=[]
    for i,y in zip(r.id,r.y):
        v=[z for z in D.get(i,[]) if z[0]<y];e=[np.log(min(p for _,p in v)) if v else 8.]
        for t in(1,2):
            q=sc.get((i,y-t,"mlb")) or sc.get((i,y-t,"aaa"));e+=list(q[1][js]) if q is not None else [np.nan]*len(js)
        o.append(e)
    return np.array(o,float)
def mat(gr,ver,Y,parts="xtcsp"):
    R=build(gr,ver);c=[k for k in R if k[:2]=="x_"];K=(R.PA>0).values|(Y==2027)&(R.y==2027).values;r=R[K].reset_index(drop=True);X=[r[c].values.astype(float)]
    if "t" in parts: X.append(teamf(gr,ver,Y)[K].values)
    if "c" in parts: X.append(extra(r,ver))
    if "s" in parts and gr=="pitching": X.append(shf(ver,Y)[K].values)
    if "p" in parts: X.append(ped(r,gr))
    return r,np.hstack(X)

WT={"PA":(.4,.4,.2),"BF":(.4,.4,.2),"SV":(.6,.2,.2),"HLD":(.6,.2,.2),"W":(.6,.2,.2)}
def fit_all(ver,st,uncond=False):
    gr="hitting" if st=="PA" else "pitching";out={};vol=st in("PA","BF")
    for Y in range(2018,2028 if ver=="jan" and not uncond else 2027):
        fn=f"cache/fit-{ver}-{st}-{Y}.pkl"
        if os.path.exists(fn): out[Y]=pickle.load(open(fn,"rb"));continue
        r,X=mat(gr,ver,Y);y=r.y.values;pa=r.PA.values;tr=y<Y;te=y==Y
        if vol: tt=pa*sc2(y);W=np.where(y==2020,.4,1.);lg=0
        else:
            t=r["t"+st].values/np.maximum(r.G.values,1);tt=t.copy();W=pa
            for z in np.unique(y[tr]): u=y==z;tt[u]-=np.average(t[u],weights=pa[u])
            u=y==Y-1;lg=np.average(t[u],weights=pa[u])
        a=(X[tr],tt[tr],W[tr],X[te]);e,h,l=WT[st];p=e*et(*a,300,ms=5)+h*hgb(*a,4)+l*ridge(*a)
        if Y==2020 and vol: p=p/2.7
        out[Y]=(r.id.values[te],np.maximum(p+lg,5 if vol else 0),pa[te],None if vol else t[te]);pickle.dump(out[Y],open(fn,"wb"));print(ver,st,Y,flush=True)
    return out
def uncond(ver,st):
    """the same inputs, trained with everybody on a roster (zeros in); a man nobody had on a roster gets 100, as Whiffs gives the rivals"""
    gr="hitting" if st=="PA" else "pitching";R=build(gr,ver);c=[k for k in R if k[:2]=="x_"];y=R.y.values;kn=known(R);out={}
    for Y in range(2018,2027):
        fn=f"cache/fitz-{ver}-{st}-{Y}.pkl"
        if os.path.exists(fn): out[Y]=pickle.load(open(fn,"rb"));continue
        X=np.hstack([R[c].values.astype(float),teamf(gr,ver,Y).values,extra(R,ver)]+([shf(ver,Y).values] if st!="PA" else []));tr=(y<Y)&kn;te=(y==Y)&(R.PA.values>0)
        a=(X[tr],(R.PA.values*sc2(y))[tr],np.where(y==2020,.4,1.)[tr],X[te]);p=.4*et(*a,200,ms=5)+.4*hgb(*a,2)+.2*ridge(*a);p=np.where(kn[te],np.maximum(p,0),100.);out[Y]=(R.id.values[te],p/(2.7 if Y==2020 else 1),R.PA.values[te],None);pickle.dump(out[Y],open(fn,"wb"));print("zeros",ver,st,Y,flush=True)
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
            print("\n"+nm,n)
            for v in("od","jan","od zeros","jan zeros"):
                if (v,s) in F: e=[sco(F[(v,s)],Y)*k for Y in ys];print("  ours "+v.ljust(12),round(float(np.mean(e)),1),[round(float(x),1) for x in e])
            for sy in("Steamer","ZiPS","Razzball","ATC","The BAT","The BAT X","Depth Charts","OOPSY","Aggregate"):
                e=[[q["wla_rmse"]*k for q in RV[str(Y)] if q["system"]==sy and q["player_type"]==pt and q["stat"]==nm] for Y in ys]
                if all(e): print("  "+sy.ljust(17),round(float(np.mean(e)),1),[round(q[0],1) for q in e])
