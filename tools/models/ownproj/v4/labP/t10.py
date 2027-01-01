from t8 import *
er=dm(ACT["ER"],wt);wo=dm(w0,wt);K={"SO":150,"BB":300,"HR":1000,"wOBA":600,"ER":600}
for c in("SO","BB","HR","wOBA","ER"):
    if c in Y:
        lg=Y[c][2];t0=Y[c][0];w=Y[c][1];pk=lg*(np.exp(F[:,nm.index("pn"+c)]/20)-1);off=pk if c=="HR" else OP[c]
    else: t0=er if c=="ER" else wo;w=wt;off=np.zeros(R)
    v=w/(1+w/K[c])
    for xn,X in(("Xa",Xa),("Xb",Xb)):
      for y0 in(2016,2013,2010):
        for lam in(2000,6000): P_(f"rd {xn} {y0} {lam}",c,off+rd(X,t0-off,v,lam=lam,y0=y0))
