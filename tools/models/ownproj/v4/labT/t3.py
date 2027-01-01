from st2 import *
VER=sys.argv[1];ys=(2018,2019,2021,2022)
def wr(a,p,w): e=(p-np.average(p,weights=w))-(a-np.average(a,weights=w));return np.sqrt(np.average(e**2,weights=w))
for gr,st in(("hitting","PA"),("pitching","BF"),("pitching","SV"),("pitching","HLD"),("pitching","W")):
    if len(sys.argv)>2 and st not in sys.argv[2].split(","): continue
    R=build(gr,VER);c=[k for k in R if k[:2]=="x_"];K=(R.PA>0).values;r=R[K].reset_index(drop=True);X0=r[c].values.astype(float);y=r.y.values;CE=extra(r,VER)
    vol=st in("PA","BF");pa=r.PA.values;g=r.G.values
    if vol: t=pa*sc2(y);W=np.where(y==2020,.4,1.)
    else: t=r["t"+st].values/g;W=pa*1.
    E={}
    for Y in ys:
        tf=teamf(gr,VER,Y)[K].values;tr=y<Y;te=y==Y
        tt=t.copy()
        if not vol:
            for z in np.unique(y[tr]): u=y==z;tt[u]-=np.average(t[u],weights=pa[u])
        sets={"base":X0,"+team":np.c_[X0,tf],"+team+club":np.c_[X0,tf,CE]}
        for s,X in sets.items():
            P={"hgb":hgb(X[tr],tt[tr],W[tr],X[te],2),"et":et(X[tr],tt[tr],W[tr],X[te])}
            P["ri"]=ridge(X[tr],tt[tr],W[tr],X[te]);P["mix"]=.4*P["hgb"]+.4*P["et"]+.2*P["ri"]
            for k in P:E.setdefault((s,k),[]).append(rm(t[te],P[k]) if vol else wr(t[te],P[k],pa[te])*1e4)
    for k,v in E.items(): print(st,VER,*k,round(np.mean(v),1),[round(z,1) for z in v],flush=True)
    print(riv("batting" if gr=="hitting" else "pitching",st if vol else st+"/G",ys),flush=True)
