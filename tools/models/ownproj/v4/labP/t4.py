from h import *
X=np.c_[Q0[:,CLEAN],XN];K={"SO":150,"BB":300,"HBP":600,"HR":1000,"S":2000,"D":2000,"T":3000};P={}
for c in COMP:
    lg=Y[c][2];t0=Y[c][0];w=Y[c][1];v=w/(1+w/K[c]);pk=lg*(np.exp(F[:,nm.index("pn"+c)]/20)-1)
    off=pk if c=="HR" else OP[c]
    a=off+gb(X,t0-off,v,ns=4);r=off+rd(X,t0-off,v,lam=2000);P[c]=(a+r)/2
    if c in("SO","BB","HR"): P_("c",c,P[c])
p=np.zeros(R);po=np.zeros(R)
for y in DEV: u=yr==y;p[u]=compose({c:(P[c]+Y[c][2])[u] for c in COMP},y);po[u]=compose({c:(OP[c]+Y[c][2])[u] for c in COMP},y)
P["wc"]=p;P_("s1 comps","wOBA",po);P_("comps","wOBA",p)
def dm(a,w):
    o=np.zeros(R)
    for y in np.unique(yr): u=yr==y;o[u]=a[u]-np.average(a[u],weights=w[u]+1e-9)
    return o
for s in(.8,.9,1.1): P_(f"s",'ER',s*p*.9) if 0 else None
er=dm(ACT["ER"],wt);wo=np.where(yr>=2015,dm(ro.w.values,wt),0);P["ert"]=er
for b in(.5,.6,.7,.8): P_(f"wc*{b}","ER",b*dm(p,wt))
v=wt/(1+wt/600)
a=gb(X,er,v);r=rd(X,er,v,lam=3000);P["era"]=a;P["err"]=r
P_("gb direct","ER",a);P_("rd direct","ER",r);P_("avg","ER",(a+r)/2);P_("avg+.6wc","ER",(a+r)/4+.3*dm(p,wt))
a=gb(X,wo,v,y0=2015);r=rd(X,wo,v,lam=3000);P["wa"]=a;P["wr"]=r
P_("gb direct","wOBA",a);P_("rd direct","wOBA",r);P_("avg","wOBA",(a+r)/2);P_("avg+wc","wOBA",(a+r)/4+.5*dm(p,wt))
pickle.dump(P,open("t4.pkl","wb"))
