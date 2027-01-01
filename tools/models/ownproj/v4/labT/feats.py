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
    fn=f"feat-{gr}-{ver}.pkl"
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
if __name__=="__main__":
    for v in("od","jan"):
        for g in("hitting","pitching"):
            r=build(g,v);print(g,v,r.shape,r[r.PA>0].groupby("y").size().to_dict(),flush=True)
