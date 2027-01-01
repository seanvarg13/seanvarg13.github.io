from m import *
ver=sys.argv[1] if len(sys.argv)>1 else "od"
for gr,st,pt in(("hitting","PA","batting"),("pitching","BF","pitching")):
    r=build(gr,ver);c=[k for k in r if k[:2]=="x_"];r=r[r.PA>0].reset_index(drop=True);X=r[c].values.astype(float);y=r.y.values;t=r.PA.values*sc2(y)
    for a in(2010,2013):
      E={k:[] for k in("hgb","et","ri","mix")}
      for Y in(2018,2019,2021,2022):
        tr=(y<Y)&(y>=a);te=y==Y;w=np.where(y==2020,.4,1.)[tr]
        P={"hgb":hgb(X[tr],t[tr],w,X[te],2),"et":et(X[tr],t[tr],w,X[te]),"ri":ridge(X[tr],t[tr],w,X[te])};P["mix"]=.4*P["hgb"]+.4*P["et"]+.2*P["ri"]
        for k in P:E[k].append(rm(t[te],P[k]))
      print(st,a,{k:(round(np.mean(v),1),[round(z,1) for z in v]) for k,v in E.items()},flush=True)
    print(riv(pt,st,(2018,2019,2021,2022)))
