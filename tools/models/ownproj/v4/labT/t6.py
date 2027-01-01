from st4 import *
VER=sys.argv[1];ys=(2018,2019,2021,2022)
for st in sys.argv[2].split(","):
    gr="hitting" if st=="PA" else "pitching";E={}
    for Y in ys:
        for parts in("xtcs","xtcsp"):
            r,X=mat(gr,VER,Y,parts);y=r.y.values;pa=r.PA.values;tr=y<Y;te=y==Y;vol=st in("PA","BF")
            if vol: t=pa*sc2(y);tt=t;W=np.where(y==2020,.4,1.);f=lambda p:rm(t[te],p)
            else:
                t=r["t"+st].values/r.G.values;tt=t.copy();W=pa;f=lambda p:wr(t[te],p,pa[te])*1e4
                for z in np.unique(y[tr]): u=y==z;tt[u]-=np.average(t[u],weights=pa[u])
            a=lambda n,p:E.setdefault((parts,n),[]).append(f(p))
            P={"et":et(X[tr],tt[tr],W[tr],X[te],200,ms=5)};P["ri"]=ridge(X[tr],tt[tr],W[tr],X[te])
            P["hgb"]=hgb(X[tr],tt[tr],W[tr],X[te],2)
            if parts=="xtcsp": P["hgb5"]=hgb(X[tr],tt[tr],W[tr],X[te],2,500,.02,5,40);P["ri1000"]=ridge(X[tr],tt[tr],W[tr],X[te],1000);P["hgbm.1"]=hgb(X[tr],tt[tr],W[tr],X[te],2,350,.03,6,30,20,.1)
            for k in P:a(k,P[k])
            a("442",.4*P["et"]+.4*P["hgb"]+.2*P["ri"]);a("333",(P["et"]+P["hgb"]+P["ri"])/3);a("e6h2r2",.6*P["et"]+.2*P["hgb"]+.2*P["ri"]);a("e7r3",.7*P["et"]+.3*P["ri"])
            if parts=="xtcsp": a("e,hm,r333",(P["et"]+P["hgbm.1"]+P["ri"])/3)
    for k,v in E.items(): print(st,VER,*k,round(np.mean(v),1),[round(float(z),1) for z in v],flush=True)
