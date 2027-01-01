# stage 1 again, with each minor league its own league and the minor-league clubs' surroundings (bat + pitch totals, three years back) taken out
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
    y,w,_=Y[c];age=ro.age.values;sc=np.sqrt(np.average(y**2,weights=w))*.6;yr=ro.y.values
    out=np.zeros(len(ro));p=S.P0.copy()
    for ty in range(2016,last+1):
        q=(yr<ty)&(yr>=ty-win);n,x,yy,ww,ag=N[c][q],X[c][q],y[q],w[q],age[q];wn=ww/ww.sum()
        f=lambda p:(wn*((S.pred(p,n,x,ag,sc)[0]-yy)/sc)**2).sum()+.0002*((p-S.P0)**2).sum()
        p=minimize(f,p,method="L-BFGS-B",options={"maxiter":60 if ty==2016 else 15}).x
        t=yr==ty;out[t]=S.pred(p,N[c][t],X[c][t],age[t],sc)[0]
        if ty==2016: u=yr<ty;out[u]=S.pred(p,N[c][u],X[c][u],age[u],sc)[0]
    return out
if __name__=="__main__":
    tag=sys.argv[1];g=float(sys.argv[2]);lr=int(sys.argv[3]);last=int(sys.argv[4]);t0=time.time()
    ro,A,N,X,Y=build(g,lr);print("built",time.time()-t0,len(ro),flush=True);act=actual(ro);O={}
    for c in COMPS:
        O[c]=fit(c,ro,N,X,Y,last);p=O[c]+Y[c][2]
        print(tag,c,[round(wrmse((Y[c][0]+Y[c][2])[ro.y==y],p[ro.y==y],ro.PA.values[ro.y==y])*1e5,1) for y in(2016,2017)+tuple(SEL)],round(time.time()-t0),flush=True)
    k={c:O[c]+Y[c][2] for c in COMPS};e=score(ro,act,compose(k,ro.y.values.clip(2015)),"wOBA",[2016,2017]+SEL);print(tag,"wOBA",np.round(e,1),round(np.mean(e[2:]),1))
    pickle.dump((ro,A,N,X,Y,O) if g==.6 and lr else O,open(f"h1-{tag}.pkl","wb"))
