from t1 import *
O1=padj(O);cat=lambda *b:np.hstack([B[x] for x in b])
def go(O,bl,lam=1500,frm=2009,ys=SEL,hl=None,comps=COMPS,flm=.5):
    """bl: list of (block, penalty multiplier)"""
    Q=np.hstack([B[x]/1. for x,_ in bl]);pen=np.concatenate([np.full(B[x].shape[1],m) for x,m in bl]);fl=np.maximum(Q[yr>=2016].std(0)*flm,1e-6);out={}
    for c in comps:
        yy,w,lg=Y[c];o=O[c].copy();R=yy-O[c]
        for y in ys:
            te=yr==y;tr=(yr<y)&(yr>=frm)&(w>0);sw=w[tr]*(.5**((y-yr[tr])/hl) if hl else 1);n=tr.sum();sw=sw/sw.mean();X=Q[tr];mu=np.average(X,axis=0,weights=sw);sd=np.maximum(np.sqrt(np.average((X-mu)**2,axis=0,weights=sw)),fl);Z=(X-mu)/sd;ym=np.average(R[tr],weights=sw)
            b=np.linalg.solve((Z*sw[:,None]).T@Z+lam*np.diag(pen),(Z*sw[:,None]).T@(R[tr]-ym));o[te]=O[c][te]+((Q[te]-mu)/sd)@b+ym
        out[c]=o
    return out
D0=[(x,1) for x in("base","O","sc","spr","sprx","od","dr","pt","rec","bats","win","scM")]
if __name__=="__main__":
    rep("D0",go(O1,D0))
    for hl in(4,8): rep(f"hl{hl}",go(O1,D0,hl=hl))
    for lam in(500,800): rep(f"lam{lam}",go(O1,D0,lam))
    NS=[z for z in D0 if z[0] not in("sc","scM","pt","rec")];a=go(O1,NS,ys=range(2009,2023),frm=2008);rep("nostat",a);
    for lam in(1500,3000): rep(f"two-step {lam}",go(a,[z for z in D0 if z[0] in("base","O","sc","scM","pt","rec")],lam,frm=2016))
    for nm in("spr","base","O","sc","pt","rec"):
        for m in(.3,3): rep(f"{nm} x{m}",go(O1,[(x,m if x==nm or (nm=='spr' and x=='sprx') else k) for x,k in D0]))
    for f in(.25,1): rep(f"floor {f}",go(O1,D0,flm=f))
