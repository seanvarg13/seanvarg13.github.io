from st3 import *
st=sys.argv[1];VER=sys.argv[2];ys=(2018,2019,2021,2022);R=build("pitching",VER);c=[k for k in R if k[:2]=="x_"];K=(R.PA>0).values;r=R[K].reset_index(drop=True);X0=r[c].values.astype(float);y=r.y.values;CE=extra(r,VER);pa=r.PA.values;g=r.G.values;t=r["t"+st].values/g
V={"ms4":dict(ms=4),"ms8":dict(ms=8),"ms15":dict(ms=15),"ms6 mf.2":dict(ms=6,mf=.2),"ms6 mf.6":dict(ms=6,mf=.6)};E={}
for Y in ys:
    tf=teamf("pitching",VER,Y)[K].values;sh=shf(VER,Y)[K].values;tr=y<Y;te=y==Y;tt=t.copy()
    for z in np.unique(y[tr]): u=y==z;tt[u]-=np.average(t[u],weights=pa[u])
    X=np.c_[X0,tf,CE,sh];a=lambda n,p:E.setdefault(n,[]).append(wr(t[te],p,pa[te])*1e4)
    P={}
    for n,k in V.items(): P[n]=et(X[tr],tt[tr],pa[tr],X[te],200,**k);a("et "+n,P[n])
    P["sq"]=et(X[tr],tt[tr],np.sqrt(pa[tr]*g[tr]),X[te],200,ms=6);a("et w sqrt(pa*g)",P["sq"]);P["g"]=et(X[tr],tt[tr],g[tr],X[te],200,ms=6);a("et w g",P["g"])
    h=hgb(X[tr],tt[tr],pa[tr],X[te],3,150,.03,6,40);a("hgb",h);h2=hgb(X[tr],tt[tr],pa[tr],X[te],3,300,.02,4,40);a("hgb4",h2);ri=ridge(X[tr],tt[tr],pa[tr],X[te]);a("ri",ri)
    a("et+h",.5*P["ms8"]+.5*h);a("et+h+ri",.5*P["ms8"]+.3*h+.2*ri)
for k,v in E.items(): print(st,VER,k,round(np.mean(v),1),[round(float(z),1) for z in v])
