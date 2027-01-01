# stage 1: one component at a time, majors and minors together
from base import *
import sys
from scipy.optimize import minimize
from concurrent.futures import ProcessPoolExecutor
LV=[1,11,12,13,14,16];NY=5
COMP={"SO":"PA","BB":"PA","HBP":"PA","HR":"BIP","S":"BIN","D":"BIN","T":"BIN"}
def arrays(gr):
    d=load(gr).copy();d["BIN"]=d.BIP-d.HR
    isp=d.pos=="P";
    lgm=d[(isp if gr=="pitching" else ~isp)].groupby(["y","sp"])[["SO","BB","HBP","HR","S","D","T","PA","BIP","BIN"]].sum()
    ro=d[(d.sp==1)&(d.y>=2008)&((d.pos=="P")==(gr=="pitching"))&(d.PA>0)].reset_index(drop=True).copy()
    ro["w"]=[0.0]*len(ro)
    for y in range(2015,2027): ro.loc[ro.y==y,"w"]=woba(ro[ro.y==y],y)
    ro["age"]=ro.y-ro.by; ro["age"]=ro.age.fillna(27)
    R=len(ro);N={};X={}
    den={c:COMP[c] for c in COMP}
    ix={}
    g=d.groupby(["id","y","sp"])[["SO","BB","HBP","HR","S","D","T","PA","BIP","BIN"]].sum()
    cols=list(g.columns);vals=g.values;ix={k:i for i,k in enumerate(g.index)}
    A=np.zeros((R,NY,len(LV),len(cols)))
    for r,(i,y) in enumerate(zip(ro.id,ro.y)):
        for t in range(NY):
            for l,sp in enumerate(LV):
                j=ix.get((i,y-1-t,sp))
                if j is not None: A[r,t,l]=vals[j]
    if gr=="pitching":
        gg=d.groupby(["id","y"])[["G","GS"]].sum();gi={k:v for k,v in zip(gg.index,gg.values)};rr=[]
        for i,y in zip(ro.id,ro.y):
            a=b=0
            for t,w in((1,1),(2,.4),(3,.15)):
                v=gi.get((i,y-t))
                if v is not None:a+=w*v[0];b+=w*v[1]
            rr.append(b/a-.4 if a else 0)
        ro["role"]=rr
    else: ro["role"]=0.
    LG={k:v for k,v in zip(lgm.index,lgm.values)}
    LG[(2027,1)]=LG[(2026,1)]
    for c in COMP:
        ci,di=cols.index(c),cols.index(COMP[c])
        n=A[:,:,:,di];m=np.zeros_like(n)
        for y in ro.y.unique():
            q=(ro.y==y).values
            for t in range(NY):
                for l,sp in enumerate(LV):
                    z=LG.get((y-1-t,sp));m[q,t,l]=z[ci]/z[di] if z is not None else 0
        N[c]=n;X[c]=A[:,:,:,ci]-n*m          # events over the league's
    Y={}
    for c in COMP:
        e=ro[c]/ro[COMP[c]].replace(0,np.nan) if COMP[c] in ro else 0
        lg={y:LG[(y,1)][cols.index(c)]/LG[(y,1)][cols.index(COMP[c])] for y in ro.y.unique()}
        Y[c]=((e-ro.y.map(lg)).fillna(0).values,ro[COMP[c]].fillna(0).values,ro.y.map(lg).values)
    return ro,A,cols,N,X,Y
def pred(p,n,x,age,sc,role=0):
    k=np.exp(p[0]);dec=1/(1+np.exp(-p[2]));rho=np.r_[1,np.exp(p[3:8])];off=np.r_[0,p[8:13]]*sc;b=np.r_[1,np.full(5,p[13])]
    w=(dec**np.arange(NY))[None,:,None]*rho
    nw=n*w;tot=nw.sum((1,2));mi=nw[:,:,1:].sum((1,2))/(tot+50)
    a=(age-27)/5
    num=(x*w*b+nw*off).sum((1,2))
    return (k*(p[1]+p[18]*role)*sc+num)/(k+tot)+sc*(p[19]*role)+sc*(p[14]*a+p[15]*a*a+p[16]*a*mi+p[17]*np.log1p(tot/300)),tot,mi
P0=np.array([6.0,-.3,.3]+[-.5,-.9,-1.2,-1.4,-2]+[0]*5+[.8]+[0,0,0,0.]+[0,0.])
def fit(a):
    gr,c=a;ro,Ar,cols,N,X,Y=DATA[gr];y,w,_=Y[c];age=ro.age.values;sc=np.sqrt(np.average(y**2,weights=w))*.6
    out=np.zeros(len(ro));p=P0.copy();par={}
    for ty in range(2016,2028):
        q=((ro.y<ty)&(ro.y>=ty-9)).values;n,x,yy,ww,ag,rl=N[c][q],X[c][q],y[q],w[q],age[q],ro.role.values[q]
        wn=ww/ww.sum()
        def f(p):
            e=(pred(p,n,x,ag,sc,rl)[0]-yy)/sc;return (wn*e*e).sum()+.002*((p-P0)**2).sum()*.1
        r=minimize(f,p,method="L-BFGS-B",options={"maxiter":60 if ty==2016 else 15});p=r.x;par[ty]=p.copy()
        t=(ro.y==ty).values
        if t.any(): out[t]=pred(p,N[c][t],X[c][t],age[t],sc,ro.role.values[t])[0]
        if ty==2016: u=(ro.y<ty).values;out[u]=pred(p,N[c][u],X[c][u],age[u],sc,ro.role.values[u])[0]
    return gr,c,out,par,sc
DATA={}
if __name__=="__main__":
    import pickle,time;t0=time.time()
    for g in ("hitting","pitching"): DATA[g]=arrays(g)
    print("arrays",time.time()-t0)
    with ProcessPoolExecutor(4) as ex: res=list(ex.map(fit,[(g,c) for c in COMP for g in DATA]))
    print("fits",time.time()-t0)
    pickle.dump((DATA,res),open("s1.pkl","wb"))
    if not os.path.exists("../wh.json"): sys.exit()
    W=json.load(open("../wh.json"))
    for gr,pt in (("hitting","batting"),("pitching","pitching")):
        ro,A,cols,N,X,Y=DATA[gr];O={c:o for g,c,o,_,_ in res if g==gr}
        print({c:np.round(par[2026],2).tolist() for g,c,_,par,_ in res if g==gr and c in("SO","HR")})
        for y in range(2016,2027):
            q=(ro.y==y).values;k={c:O[c][q]+Y[c][2][q] for c in COMP};bip=1-k["SO"]-k["BB"]-k["HBP"];hr=k["HR"]*bip;bn=bip-hr
            z=C[y];p=z[0]*k["BB"]+z[1]*k["HBP"]+z[5]*hr+bn*(z[2]*k["S"]+z[3]*k["D"]+z[4]*k["T"])
            rf={r["system"]:round(r["wla_rmse"],5) for r in W[str(y)] if r["player_type"]==pt and r["stat"]=="wOBA" and r["system"] in("Steamer","ZiPS","Aggregate","Marcel","OOPSY")}
            print(pt,y,round(wrmse(ro.w[q].values,p,ro.PA[q].values),5),rf)
