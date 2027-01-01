# stage 1: everybody on a club, cross-fitted by season within the seasons before Y; gives each man's teammates' expected time and saves
from m import *
def known(r): return (r.team.notna()|(r.x_G1>0)|(r.get("x_sg",0)>=3)).values
def stage1(gr,ver):
    fn=f"s1-{gr}-{ver}.pkl"
    if os.path.exists(fn): return pickle.load(open(fn,"rb"))
    r=build(gr,ver);c=[k for k in r if k[:2]=="x_"];X=r[c].values.astype(float);y=r.y.values;kn=known(r);out={}
    G=r.G.values;T={"U":(r.PA.values*sc2(y),np.where(y==2020,.4,1.)*kn)}
    if gr=="pitching":
        g=np.maximum(G,1)
        T["S"]=(r.tSV.values/g,r.G.values*1.);T["H"]=(r.tHLD.values/g,r.G.values*1.);T["Q"]=(r.tGS.values/g,np.minimum(r.G.values,30)*1.)
    for Y in range(2018,2028):
        if not (y==Y).any(): continue
        o={}
        for k,(t,w) in T.items():
            p=np.full(len(r),np.nan)
            for b in range(5):
                te=(y<Y)&(y%4==b) if b<4 else y==Y;tr=(y<Y)&~te&(w>0);p[te]=hgb(X[tr],t[tr],w[tr],X[te],2,150,.05)
            o[k]=p
        out[Y]=o;print(gr,ver,Y,flush=True)
    pickle.dump(out,open(fn,"wb"));return out
if __name__=="__main__":
    for v in("od","jan"):
        for g in("hitting","pitching"): stage1(g,v)
