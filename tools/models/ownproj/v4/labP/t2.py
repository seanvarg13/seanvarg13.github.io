from h import *
X=np.c_[Q0[:,CLEAN],XN];XF=np.c_[Q0,XN];t0=Y["HR"][0];w=Y["HR"][1];c="HR"
pk=(F[:,nm.index("pnHR")])/20;lg=Y[c][2]
print("zero",score(ACT[c],np.zeros(R)))
for m in(0,.5,.75,1,1.25): 
    o=O0[c]*m+(lg)*(np.exp(pk)-1); P_(f"s1*{m}+pn",c,o)
base=lg*(np.exp(pk)-1)
S={}
for off,nmn in((OP[c],"OP"),(base,"park only"),(OP[c]*.5+base*.5,"half")):
    for lam in(300,1000,3000): S[(nmn,"rd",lam)]=p=off+rd(X,t0-off,w,lam=lam);P_(f"rd {nmn} {lam}",c,p)
    S[(nmn,"gb")]=p=off+gb(X,t0-off,w);P_(f"gb {nmn}",c,p);P_(f"gb+rd {nmn}",c,(p+S[(nmn,"rd",1000)])/2)
    p=off+gb(X,t0-off,w,it=250,lr=.02,lf=4,ms=100);P_(f"gb250/4 {nmn}",c,p)
pickle.dump(S,open("t2.pkl","wb"))
