from t11 import *
pk={c:O1[c]-O[c] for c in COMPS};mk=lambda m,**k:{c:O[c]+pk[c]*k.get(c,m) for c in COMPS}
for m in(0,.3,.5): rep(f"park {m}",go(F.ALL,o=mk(m)))
for c in COMPS: rep(f"park .6, {c} 1",go(F.ALL,o=mk(.6,**{c:1})));rep(f"park .6, {c} .2",go(F.ALL,o=mk(.6,**{c:.2})))
al=[x for x in F.ALL]
for lam in(1000,2500): rep(f".6 lam{lam}",go(al,lam,o=mk(.6)))
K,k1,k2,_=F.rates(ro,mk(.6),Y,B,YS);rep(".6 mean(1,2)",K);rep(".6 k2",k2)
h=go(al,hl=5,o=mk(.6));rep(".6 hl5",h)
