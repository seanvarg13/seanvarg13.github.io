from h import *
X=np.c_[Q0[:,CLEAN],XN]
for c,ks in(("HR",(300,1000,1e9)),("BB",(150,500,1e9)),("SO",(70,200,600,1e9))):
    lg=Y[c][2];t0=Y[c][0];w=Y[c][1];pk=lg*(np.exp(F[:,nm.index("pn"+c)]/20)-1)
    for on,off in((("park",pk),("half",(OP[c]+pk)/2)) if c!="HR" else (("park",pk),)):
      for k in ks:
        v=w/(1+w/k);a=off+gb(X,t0-off,v,ns=3);r=off+rd(X,t0-off,v,lam=2000)
        P_(f"gb {on} k{k:.0f}",c,a);P_(f"rd {on} k{k:.0f}",c,r);P_(f"avg {on} k{k:.0f}",c,(a+r)/2)
    a=off+gb(X,t0-off,w,ns=3,it=250,lf=6);P_("gb 250 it",c,a)
