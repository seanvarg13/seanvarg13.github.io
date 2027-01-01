from ev import *
import sys
ro,A,N,X,Y,O=pickle.load(open("h1-lgpk.pkl","rb"));B=pickle.load(open("feat.pkl","rb"));F3=pickle.load(open("f3.pkl","rb"))["hitting"];nm=list(F3[1]);act=actual(ro);yr=ro.y.values
PK={c:(F3[0][:,nm.index("pn"+c)]-F3[0][:,nm.index("po"+c)])/20 for c in COMPS}
def padj(O,m=1.): return {c:O[c]+(Y[c][2]+O[c])*(np.exp(m*PK[c])-1) for c in COMPS}
def ridge(X,y,w,lam,fl):
    sw=w/w.mean();mu=np.average(X,axis=0,weights=sw);ym=np.average(y,weights=sw);Xc=X-mu;sd=np.maximum(np.sqrt(np.average(Xc**2,axis=0,weights=sw)),fl);Z=Xc/sd
    b=np.linalg.solve((Z*sw[:,None]).T@Z+lam*np.eye(Z.shape[1]),(Z*sw[:,None]).T@(y-ym));return lambda Q:((Q-mu)/sd)@b+ym
def fitr(O,Q,lam=3000,ys=SEL,frm=2016,fl=None):
    fl=np.maximum(Q[yr>=2016].std(0)*.5,1e-6) if fl is None else fl;out={}
    for c in COMPS:
        yy,w,lg=Y[c];o=O[c].copy()
        for y in ys: te=yr==y;tr=(yr<y)&(yr>=frm)&(w>0);o[te]=O[c][te]+ridge(Q[tr],(yy-O[c])[tr],w[tr],lam,fl)(Q[te])
        out[c]=o
    return out
def rep(tag,K,ys=SEL):
    k={c:K[c]+Y[c][2] for c in COMPS};P={"wOBA":compose(k,yr.clip(2015)),"SO":k["SO"],"BB":k["BB"],"HR":k["HR"],"BABIP":k["S"]+k["D"]+k["T"]}
    print(tag.ljust(34)," ".join(f"{s} {np.mean(score(ro,act,P[s],s,ys)):.1f}" for s in P),[round(v) for v in score(ro,act,P["wOBA"],"wOBA",ys)],flush=True)
    return P
if __name__=="__main__":
    O1=padj(O);rep("s1",O);rep("s1+park",O1);cat=lambda *b:np.hstack([B[x] for x in b])
    b0=("base","O","sc")
    for lam in(1000,3000,6000): rep(f"base O sc {lam}",fitr(O1,cat(*b0),lam))
    rep("frm2013",fitr(O1,cat(*b0),3000,frm=2013));rep("scM+scm",fitr(O1,cat("base","O","scM","scm")))
    for x in("bats","Om0","scM","scm","scd","pt","rec","plat","spr","od","dr"): rep("+"+x,fitr(O1,cat(*b0,x)))
    rep("+spr od dr pt",fitr(O1,cat(*b0,"spr","od","dr","pt")));rep("+spr od dr pt rec",fitr(O1,cat(*b0,"spr","od","dr","pt","rec","bats")))
    rep("+..frm2013",fitr(O1,cat(*b0,"spr","od","dr","pt","rec","bats"),frm=2013))
