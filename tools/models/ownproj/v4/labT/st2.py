from st1 import *
def rk(v): return (-v).argsort().argsort()
def teamf(gr,ver,Y):
    """team context for every row of seasons <=Y from stage-1 numbers made without that row's season"""
    fn=f"tf-{gr}-{ver}-{Y}.pkl"
    if os.path.exists(fn): return pickle.load(open(fn,"rb"))
    r=build(gr,ver);S=stage1(gr,ver)[Y];y=r.y.values;kn=known(r);n=len(r);U=np.clip(np.nan_to_num(S["U"]),0,None);F={}
    inj=np.isin(r.x_st.values,[4,5]);tal=r.x_tal.values
    def put(k): F[k]=np.full(n,np.nan);return F[k]
    if gr=="hitting":
        ps=r[["x_p"+p for p in POS]].values;cols=[put(k) for k in("U","tsum","comp","compb","rt","rp","ninj","injm","talr","cmax","sumr","nact")]
    else: 
        V,H,Q=[np.nan_to_num(S[k]) for k in "SHQ"];cols=[put(k) for k in("U","V","H","Q","tsumS","tsumR","rS","rR","rV","vmax","vsum","vgap","hsum","rH","injS","ninj","l3lead","l3oth","l3own","csvmax","tV","teamW","talr","vinj","r5")]
        l3=r.x_l3sv.values;cs=r.x_csvg.values
    ix={}
    for j,(yy,t,k) in enumerate(zip(y,r.team,kn)):
        if yy<=Y and k and t is not None and t==t: ix.setdefault((yy,t),[]).append(j)
    for (yy,t),J in ix.items():
        J=np.array(J);u=U[J]
        if gr=="hitting":
            p=ps[J];cl=p*[1,1,1,1,1,1,1,1,1];L=(u[:,None]*cl).sum(0);own=u[:,None]*cl;C=(cl*(L-own)).sum(1)
            al=p@np.array([[.0 if a!=b else 1 for b in POS] for a in POS]);D=p@p.T;np.fill_diagonal(D,0);b=u[None]>u[:,None]
            Cb=(D*b*u[None]).sum(1);ij=inj[J]
            res=[u,np.full(len(J),u.sum()),C,Cb,rk(u),(D*b).sum(1),np.full(len(J),ij.sum()),(D*(ij*r.x_wPA.values[J])[None]).sum(1),rk(tal[J]),(D*u[None]).max(1),u/u.sum()*6200,np.full(len(J),(r.x_st.values[J]==1).sum())]
        else:
            q=np.clip(Q[J],0,1);v=V[J];h=H[J];sp=q>.5;ij=inj[J];us=u*q;ur=u*(1-q)
            vo=np.array([np.max(np.delete(v,a)) if len(v)>1 else 0 for a in range(len(J))]);lo=np.array([np.max(np.delete(l3[J],a)) if len(J)>1 else 0 for a in range(len(J))]);co=np.array([np.max(np.delete(cs[J],a)) if len(J)>1 else 0 for a in range(len(J))])
            o=np.ones(len(J));res=[u,v,h,q,o*us.sum(),o*ur.sum(),rk(us),rk(ur),rk(v),vo,o*v.sum(),v-vo,o*h.sum(),rk(h),o*(r.x_wPA.values[J]*ij*q).sum(),o*ij.sum(),o*l3[J].max(),lo,l3[J]/(l3[J].sum()+2),co,v/(v.sum()+.1),o*(tal[J]*u).sum()/max(u.sum(),1),rk(tal[J]),o*(v*ij).sum(),us-np.sort(us)[::-1][min(4,len(us)-1)]]
        for cc,vv in zip(cols,res): cc[J]=vv
    o=pd.DataFrame(F).add_prefix("t_");pickle.dump(o,open(fn,"wb"));return o
# the club's runs last season and its hitters' talent: wins and holds follow the club
def club(ver):
    fn=f"club-{ver}.pkl"
    if os.path.exists(fn): return pickle.load(open(fn,"rb"))
    o={}
    for gr in("hitting","pitching"):
        r=build(gr,ver);k=known(r)&r.team.notna().values;q=r[k];w=q.x_wPA.values+40
        q=q.assign(w=w,z=w*q.x_tal)
        for (y,t),g in q.groupby(["y","team"]): o[(gr,y,t)]=g.z.sum()/g.w.sum()
    d=load("pitching");d=d[d.sp==1].groupby(["y","team"])[["W","G","R","SV","HLD","GS"]].sum();W={k:v for k,v in zip(d.index,d.values)}
    pickle.dump((o,W),open(fn,"wb"));return o,W
def extra(r,ver):
    o,W=club(ver);a=[]
    for y,t in zip(r.y,r.team):
        v=W.get((y-1,t));v2=W.get((y-2,t));a.append([o.get(("hitting",y,t),np.nan),o.get(("pitching",y,t),np.nan)]+([v[0]/v[5],v[2]/v[5],v[3]/v[5],v[4]/v[5]] if v is not None and v[5] else [np.nan]*4)+([v2[0]/v2[5]] if v2 is not None and v2[5] else [np.nan]))
    return np.array(a,float)
if __name__=="__main__":
    for v in("od","jan"):
        for g in("hitting","pitching"):
            for Y in range(2018,2028 if v=="jan" else 2027): teamf(g,v,Y)
        club(v)
    print("ok")
