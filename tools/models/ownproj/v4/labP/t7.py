from h import *
from newf2 import build2
X2,N2=build2();X0=np.c_[Q0[:,CLEAN],XN];g=lambda *p:X2[:,[any(n.startswith(q) for q in p) for n in N2]]
w=(ro.BIP-ro.HR).values.astype(float);bab=((ro.S+ro.D+ro["T"])/(ro.BIP-ro.HR).replace(0,np.nan)).fillna(0).values;ACT["BAB"]=bab;SN["BAB"]="BABIP"
lg=sum(Y[c][2] for c in "SDT");off=sum(OP[c] for c in "SDT");pk=sum(Y[c][2]*(np.exp(F[:,nm.index("pn"+c)]/20)-1) for c in "SDT");t0=np.where(w>0,bab-lg,0)
P_("park","BAB",pk);v=w/(1+w/1500)
for on,of in(("half",off*.5+pk*.5),("park",pk)):
  for n,X in(("X0",X0),("+def",np.c_[X0,g("t_")]),("+rates",np.c_[X0,g("b","q")]),("+dh",np.c_[X0,g("d_")]),("+all",np.c_[X0,X2]),("only few",np.c_[X2,XN])):
    a=of+gb(X,t0-of,v,ns=3);r=of+rd(X,t0-of,v,lam=3000);P_(f"{on} gb {n}","BAB",a);P_(f"{on} rd {n}","BAB",r);P_(f"{on} avg {n}","BAB",(a+r)/2)
