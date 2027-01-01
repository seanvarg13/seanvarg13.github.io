from t4 import *
import time
D1=D0+[("pos",1),("Oa",1)]
K1=go(O1,D1);P1=rep("D1",K1);y15=yr.clip(2015)
# direct wOBA
den=ro.PA.values;wx=np.zeros(len(ro));act7={c:Y[c][0]+Y[c][2] for c in COMPS};wx=compose(act7,y15);p0=compose({c:O1[c]+Y[c][2] for c in COMPS},y15)
res=wx-p0
for y in np.unique(yr): u=yr==y;res[u]-=np.average(res[u],weights=den[u])
Q=np.hstack([B[x] for x,_ in D1]);fl=np.maximum(Q[yr>=2016].std(0)*.5,1e-6)
def std(tr):
    sw=den[tr]/den[tr].mean();mu=np.average(Q[tr],axis=0,weights=sw);sd=np.maximum(np.sqrt(np.average((Q[tr]-mu)**2,axis=0,weights=sw)),fl);return ((Q-mu)/sd).clip(-5,5)
sh=lambda t,p:print(t.ljust(30),"wOBA %.1f"%np.mean(score(ro,act,p,"wOBA",SEL)),"| with D1 %.1f"%np.mean(score(ro,act,(p+P1["wOBA"])/2,"wOBA",SEL)),np.round(score(ro,act,(p+P1["wOBA"])/2,"wOBA",SEL)),flush=True)
for lam in(1500,4000,10000):
    p=p0.copy()
    for y in SEL: tr=(yr<y)&(yr>=2009);te=yr==y;p[te]+=ridge(Q[tr],res[tr],den[tr].astype(float),lam,fl)(Q[te])
    sh(f"direct ridge {lam}",p)
t0=time.time()
def krr(target,w,gam,lam,lin):
    out=np.zeros(len(ro))
    for y in SEL:
        tr=(yr<y)&(yr>=2011)&(w>0);te=yr==y;Z=std(tr);a,b=Z[tr].astype(np.float32),Z[te].astype(np.float32);d=a.shape[1]
        k=lambda u,v:np.exp(-gam*((u**2).sum(1)[:,None]+(v**2).sum(1)[None]-2*u@v.T)/d)+lin*u@v.T/d
        ww=w[tr]/w[tr].mean();m=np.average(target[tr],weights=ww);al=np.linalg.solve(k(a,a)+np.diag(lam/ww),target[tr]-m);out[te]=k(b,a)@al+m
    return out
for gam,lam,lin in((.5,20,0),(.5,60,0),(.15,20,0),(.5,60,1)):
    p=p0+krr(res,den.astype(float),gam,lam,lin);sh(f"krr {gam} {lam} {lin}",p);print(round(time.time()-t0))
