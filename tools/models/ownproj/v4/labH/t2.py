from t1 import *
O1=padj(O);cat=lambda *b:np.hstack([B[x] for x in b])
b=("base","O","sc","spr","od","dr","pt","rec","bats")
for f in(2008,2011,2013,2016): rep(f"all frm{f}",fitr(O1,cat(*b),frm=f))
for lam in(1000,2000): rep(f"all 2011 lam{lam}",fitr(O1,cat(*b),lam,frm=2011))
for x in b[1:]: rep("-"+x,fitr(O1,cat(*[q for q in b if q!=x]),frm=2011))
for x in("sprx","spr2","win","post","ind","scM","scd","Om0","plat"): rep("+"+x,fitr(O1,cat(*b,x),frm=2011))
