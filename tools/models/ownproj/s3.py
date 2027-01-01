import pickle,json,numpy as np,pandas as pd,sys,time,os
from base import *
from s1 import COMP,LV
from s2 import compose,HF,PF
CX=json.load(open("ctx.json"))
TEAM={(y,i):t for y,i,t,_ in CX["ro"]}
def parks():
    K={"SO":"strikeOuts","BB":"baseOnBalls","HBP":"hitByPitch","HR":"homeRuns","D":"doubles","T":"triples","H":"hits","PA":"plateAppearances"}
    A={}
    for y,g,t,c,s in CX["sp"]:
        v=np.array([float(s.get(k,s.get("battersFaced") if k=="plateAppearances" else 0) or 0) for k in K.values()]);A.setdefault((y,t),{}).setdefault(c,np.zeros(8));A[(y,t)][c]+=v
    def rt(v):
        so,bb,hb,hr,d,t3,h,pa=v;bip=pa-so-bb-hb;bn=bip-hr
        return np.array([so/pa,bb/pa,hb/pa,hr/bip,(h-hr-d-t3)/bn,d/bn,t3/bn])
    F={(y,t):np.clip(np.log((rt(a["h"])+2e-4)/(rt(a["a"])+2e-4)),-.8,.8) for (y,t),a in A.items() if "h" in a and "a" in a and min(a["h"][7],a["a"][7])>500}
    yrs=sorted({y for y,_ in F});ts={t for _,t in F};out={}
    sh=np.array([.5,.35,.1,.7,.5,.6,.5])
    for y in range(2012,2028):
        for t in ts:
            v=[F[(y-k,t)] for k in range(1,7) if (y-k,t) in F];out[(y,t)]=(np.mean(v,0)*len(v)/(len(v)+np.array([2,4,12,1,2,1.5,2]))*.5) if v else np.zeros(7)
    dfn={}
    for y in range(2013,2028):
        b={}
        for t in ts:
            q=[s for yy,g,tt,c,s in CX["sp"] if yy==y-1 and g=="pitching" and tt==t];
            h=sum(s["hits"]-s["homeRuns"] for s in q);n=sum((s.get("battersFaced") or s.get("plateAppearances"))-s["strikeOuts"]-s["baseOnBalls"]-s["hitByPitch"]-s["homeRuns"] for s in q);b[t]=h/n if n else np.nan
        m=np.nanmean(list(b.values()));dfn[y]={t:(0 if np.isnan(v) else (v-m)*100) for t,v in b.items()}
    return out,dfn
PK,DF=parks()
def extra(gr,ro):
    d=load(gr);m=d[d.sp==1].groupby(["id","y","team"]).PA.sum();by={}
    for (i,y,t),n in m.items(): by.setdefault((i,y),[]).append((t,n))
    dd=d.groupby(["id","y","sp"])[["G","GS","PA"] if gr=="pitching" else ["G","PA","SB"]].sum();dx={k:v for k,v in zip(dd.index,dd.values)}
    X=[]
    for i,y in zip(ro.id,ro.y):
        t=TEAM.get((y,i)) or (max(by[(i,y-1)],key=lambda z:z[1])[0] if (i,y-1) in by else None)
        z=np.zeros(7);old=np.zeros(7);w=0
        if t: z=PK.get((y,t),z)
        for k in range(1,4):
            for tt,n in by.get((i,y-k),[]):
                ww=n*.65**(k-1);old+=ww*PK.get((y-k+1,tt),np.zeros(7));w+=ww
        old=old/(w+np.array([150,300,600,900,2500,1500,1200.]));e=list(z*20)+list(old*20)+[DF.get(y,{}).get(t,0) if t else 0]
        if gr=="pitching":
            def rs(f):
                g=gs=p=0
                for k,wk in((1,1),(2,.5),(3,.25)):
                    for s in f:
                        v=dx.get((i,y-k,s))
                        if v is not None: g+=wk*v[0];gs+=wk*v[1];p+=wk*v[2]
                return gs/(g+1e-9) if g else .4,p/(g+3)/10
            a,b=rs([1]),rs([11,12,13,14]);l1=dx.get((i,y-1,1));e+=[a[0],a[1],b[0],b[1],l1[1]/l1[0] if l1 is not None and l1[0] else a[0],a[0]*a[1]]
        X.append(e)
    c=list(COMP);return np.array(X,float),["pn_"[:2]+k for k in c]+["po"+k for k in c]+["def"]+(["rs","rl","ms","ml","r1","rx"] if gr=="pitching" else [])
def ridge(X,y,w,lam,fl):
    sw=w/w.mean();mu=np.average(X,axis=0,weights=sw);ym=np.average(y,weights=sw);Xc=X-mu;sd=np.maximum(np.sqrt(np.average(Xc**2,axis=0,weights=sw)),fl);Z=Xc/sd
    b=np.linalg.solve((Z*sw[:,None]).T@Z+lam*np.eye(Z.shape[1]),(Z*sw[:,None]).T@(y-ym));return lambda Q:((Q-mu)/sd)@b+ym
if __name__=="__main__":
    DATA,res=pickle.load(open("s1.pkl","rb"));F2=pickle.load(open("f2.pkl","rb"));W=json.load(open("../wh.json"));sv={}
    for gr,pt in(("hitting","batting"),("pitching","pitching")):
        ro,A,cols,N,X,Y=DATA[gr];O={c:o for g,c,o,_,_ in res if g==gr};F,nm=F2[gr];E,en=extra(gr,ro);F=np.c_[F,E];nm=nm+en;sv[gr]=(F,nm)
        fl=np.array([.15 if n[:2] in("M_","m_","d_") else .05 for n in nm]);yr=ro.y.values;ys=range(2018,2027)
        g=lambda f:np.array([f(n) for n in nm]);B=g(lambda n:"_" not in n and n not in en);M=g(lambda n:n[:2]=="M_");m=g(lambda n:n[:2]=="m_");P=g(lambda n:n in en)
        sets={"B+M":B|M,"B+M+park/role":B|M|P,"B+M+m+park":B|M|m|P}
        for sn,q in sets.items():
            for lam in(300,1000,3000):
                R={}
                for y in ys:
                    tr=(yr<y)&(yr>=2016);te=yr==y;k={}
                    for c in COMP:
                        yy,w,lg=Y[c];k[c]=O[c][te]+ridge(F[tr][:,q],(yy-O[c])[tr],w[tr],lam,fl[q])(F[te][:,q])+lg[te]
                    R[y]=wrmse(ro.w[te].values,compose(k,y),ro.PA[te].values)
                print(pt,sn,lam,round(np.mean([e for y,e in R.items() if y!=2020])*1e5,1),"18-24",round(np.mean([e for y,e in R.items() if y!=2020 and y<2025])*1e5,1),{y:round(e*1e5) for y,e in R.items()},flush=True)
        for s in("Steamer","ZiPS","Aggregate"):
            v=[r["wla_rmse"]*1e5 for y in(2018,2019,2021,2022,2023,2024) for r in W[str(y)] if r["player_type"]==pt and r["stat"]=="wOBA" and r["system"]==s];print("   18-24",s,round(np.mean(v),1))
    pickle.dump(sv,open("f3.pkl","wb"))
