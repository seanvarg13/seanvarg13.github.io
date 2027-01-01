from h import *
from newf2 import build2
X2,N2=build2();g=lambda *p:X2[:,[any(n.startswith(q) for q in p) for n in N2]]
Xa=np.c_[Q0[:,CLEAN],XN,g("d_")];Xb=np.c_[Xa,g("b","q")]
def et(X,t,w,ys=DEV,ms=12,n=200,mf=.3,y0=2013):
    X=np.where(np.isnan(X),-9,X).astype(np.float32);o=np.zeros(R)
    for y in ys:
        te=yr==y;tr=(yr<y)&(yr>=y0)&(w>0);o[te]=ET(n_estimators=n,min_samples_leaf=ms,max_features=mf,random_state=0).fit(X[tr],t[tr],sample_weight=w[tr]).predict(X[te])
    return o
w0=ro.w.values.copy()
for y in range(2008,2015): u=yr==y;w0[u]=woba(ro[u],2015)
def dm(a,w):
    o=np.zeros(R)
    for y in np.unique(yr): u=yr==y;o[u]=a[u]-np.average(a[u],weights=w[u]+1e-9)
    return o
if __name__=="__main__":
    K={"SO":150,"BB":300,"HR":1000,"wOBA":600,"ER":600};import time
    er=dm(ACT["ER"],wt);wo=dm(w0,wt)
    for c in("HR","SO","BB","wOBA","ER"):
        t1=time.time()
        if c in Y:
            lg=Y[c][2];t0=Y[c][0];w=Y[c][1];pk=lg*(np.exp(F[:,nm.index("pn"+c)]/20)-1);off=pk if c=="HR" else OP[c]
        else: t0=er if c=="ER" else wo;w=wt;off=np.zeros(R)
        v=w/(1+w/K[c]);X=Xb if c=="HR" else Xa
        a=off+gb(X,t0-off,v,ns=4);r=off+rd(X,t0-off,v,lam=2000)
        P_("gb+rd",c,(a+r)/2)
        for ms in(5,15):
            e=off+et(X,t0-off,v,ms=ms,n=150);P_(f"et{ms}",c,e);P_(f"gb+rd+et{ms}",c,(a+r+e)/3)
        print(time.time()-t1,flush=True)
