# who closes: one softmax a club over everybody on it, fitted to each man's share of the club's saves; cross-fitted by season
from st2 import *
from scipy.optimize import minimize
def clf(ver):
    """design matrix for the softmax"""
    r=build("pitching",ver);g=lambda k:r[k].values.astype(float) if k in r else np.zeros(len(r));L=np.log1p
    st=g("x_st");il=np.isin(st,[4,5])*1.;d60=(st==5)*1.;rm_=(st==2)*1.;no=(st==0)*1.;mv=(g("x_moved")>=2)*1.
    sv1=L(g("x_SV1"));cs=L(g("x_csv"));l3=L(g("x_l3sv"));F=[sv1,L(g("x_SV2")),L(g("x_SV3")),cs,g("x_csvg"),l3,L(g("x_l7sv")),g("x_svg1"),g("x_svg2"),L(g("x_HLD1")),g("x_hdg1"),L(g("x_l3h")),L(g("x_l3gf")),g("x_tal"),g("x_tso"),g("x_tbb"),g("x_sh1"),g("x_sh2"),L(g("x_G1")),L(g("x_wPA")),g("x_age")/10,(g("x_age")/10)**2,
       il,d60,rm_,no,il*sv1,rm_*sv1,d60*sv1,il*cs,mv,mv*sv1,mv*cs,mv*l3,g("x_sgn"),g("x_sgn")*cs,g("x_mil"),g("x_mil")*cs,L(g("x_ssv")),L(g("x_sgf")),g("x_sgs"),L(g("x_sg")),np.maximum(g("x_sog"),0),L(g("x_qgf")*(g("x_qgf")>0)),L(np.maximum(g("x_qsv"),0)),g("x_skbb"),g("x_msv1"),g("x_mgs1"),(g("x_end1")>=4)*1.,(g("x_end1")>=4)*sv1,g("x_exp")/10,l3*g("x_tal"),sv1*g("x_tal"),l3*sv1,np.minimum(g("x_pld"),400)/100]
    X=np.nan_to_num(np.array(F).T)
    for a in("fbv","whf","siera"): pass
    return r,X
def groups(r,y,ok):
    d={}
    for j,(yy,t,k) in enumerate(zip(y,r.team,ok)):
        if k and t is not None and t==t: d.setdefault((yy,t),[]).append(j)
    return d
def fitcl(X,Yt,gid,lam,H=0,seed=0,wt=None):
    """rows sorted by club id gid (0..n-1)"""
    n=gid.max()+1;p=X.shape[1];rs=np.random.RandomState(seed);wt=np.ones(n) if wt is None else wt
    def unp(t):
        b=t[:p]
        if H: return b,t[p:p+p*H].reshape(p,H),t[p+p*H:]
        return b,None,None
    def f(t):
        b,W,v=unp(t);s=X@b
        if H: h=np.tanh(X@W);s=s+h@v
        m=np.maximum.reduceat(s,np.r_[0,np.flatnonzero(np.diff(gid))+1]);e=np.exp(s-m[gid]);Z=np.bincount(gid,e);q=e/Z[gid]
        l=-(wt[gid]*Yt*(np.log(q+1e-12))).sum()+.5*lam*(b@b);g=wt[gid]*(q*np.bincount(gid,Yt)[gid]-Yt);G=X.T@g+lam*b
        if H:
            l+=.5*lam*((W**2).sum()+v@v);gv=h.T@g+lam*v;gW=X.T@((g[:,None]*(1-h**2))*v[None])+lam*W;G=np.r_[G,gW.ravel(),gv]
        return l,G
    t0=np.r_[np.zeros(p),rs.normal(0,.1,p*H+H)] if H else np.zeros(p)
    t=minimize(f,t0,jac=True,method="L-BFGS-B",options=dict(maxiter=300)).x;b,W,v=unp(t)
    return (lambda Q:Q@b+np.tanh(Q@W)@v) if H else (lambda Q:Q@b)
def shares(ver,col="tSV",H=0,lam=3.,Y=2018,X=None,r=None,seeds=1):
    y=r.y.values;k=known(r);ix=groups(r,y,k&(y<=Y));keys=list(ix);J=np.concatenate([ix[a] for a in keys]);gid=np.repeat(np.arange(len(keys)),[len(ix[a]) for a in keys]);gy=np.array([a[0] for a in keys])
    sv=np.nan_to_num(r[col].values)[J];tot=np.bincount(gid,sv);Yt=sv/np.maximum(tot,1)[gid];mu=X[J].mean(0);sd=X[J].std(0)+1e-6;Z=np.clip((X-mu)/sd,-5,5);o=np.full(len(r),np.nan)
    for b in range(5):
        te=(gy<Y)&(gy%4==b) if b<4 else gy==Y;tr=(gy<Y)&~te
        if not te.any(): continue
        q=tr[gid];_,g2=np.unique(gid[q],return_inverse=True);s=0
        for sd_ in range(seeds):
            f=fitcl(Z[J[q]],Yt[q],g2,lam,H,sd_);qq=te[gid];s_=f(Z[J[qq]]);gg=gid[qq];m=np.full(len(keys),-1e9);np.maximum.at(m,gg,s_);e=np.exp(s_-m[gg]);s=s+e/np.bincount(gg,e,minlength=len(keys))[gg]
        o[J[qq]]=s/seeds
    return o
