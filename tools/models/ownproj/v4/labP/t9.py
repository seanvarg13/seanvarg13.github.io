from t8 import *
gss=(ro.GS/ro.G.replace(0,np.nan)).fillna(0).values;Xr=np.c_[Xa,g("e_")];YS=list(range(2014,2027))
if not os.path.exists("rolep.npy"):
    o=gb(Xr,gss,ro.G.values.astype(float),ys=YS,it=200,lf=10,ms=40,mf=.3,ns=3,ny=9);bf=np.minimum(ro.PA/ro.G.replace(0,np.nan),27).fillna(0).values/10
    o2=gb(Xr,bf,ro.G.values.astype(float),ys=YS,it=200,lf=10,ms=40,mf=.3,ns=3,ny=9);np.save("rolep.npy",np.c_[o,o2])
RP=np.load("rolep.npy");RP[yr<2014]=np.nan
print("role r",[round(np.corrcoef(RP[yr==y,0],gss[yr==y])[0,1],3) for y in range(2014,2023)])
i_rs=nm.index("rs");hist_gs=F[:,i_rs];d=(RP[:,0]-hist_gs)
er=dm(ACT["ER"],wt);wo=dm(w0,wt);K={"SO":150,"BB":300,"HR":1000,"wOBA":600,"ER":600}
for c in("SO","wOBA","ER","HR","BB"):
    if c in Y:
        lg=Y[c][2];t0=Y[c][0];w=Y[c][1];pk=lg*(np.exp(F[:,nm.index("pn"+c)]/20)-1);off=pk if c=="HR" else OP[c]
    else: t0=er if c=="ER" else wo;w=wt;off=np.zeros(R)
    v=w/(1+w/K[c])
    for n,X in(("base",Xa),("+role pred",np.c_[Xa,RP,d]),("+ORACLE",np.c_[Xa,gss,gss-hist_gs])):
        a=off+gb(X,t0-off,v,ns=3);r=off+rd(X,t0-off,v,lam=2000);P_(f"gb {n}",c,a);P_(f"gb+rd {n}",c,(a+r)/2)
