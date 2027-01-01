from h import *
from newf2 import build2
X2,N2=build2();X0=np.c_[Q0[:,CLEAN],XN];g=lambda *p:X2[:,[any(n.startswith(q) for q in p) for n in N2]]
K={"SO":150,"BB":300,"HBP":600,"HR":1000,"S":2000,"D":2000,"T":3000}
import sys
for c in sys.argv[1:]:
    lg=Y[c][2];t0=Y[c][0];w=Y[c][1];v=w/(1+w/K[c]);pk=lg*(np.exp(F[:,nm.index("pn"+c)]/20)-1);off=pk if c=="HR" else OP[c]
    for n,X in(("X0",X0),("+rates",np.c_[X0,g("b","q")]),("+dh",np.c_[X0,g("d_")]),("+lev",np.c_[X0,g("e_")]),("+def",np.c_[X0,g("t_")]),("+all",np.c_[X0,X2])):
        a=off+gb(X,t0-off,v,ns=3);r=off+rd(X,t0-off,v,lam=2000)
        P_(f"gb {n}",c,a);P_(f"rd {n}",c,r);P_(f"avg {n}",c,(a+r)/2)
