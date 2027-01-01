# playing time and the counting rates, walk-forward
import os
os.environ["OMP_NUM_THREADS"]="1";os.environ["OPENBLAS_NUM_THREADS"]="1"
from s4 import *
W=json.load(open("../wh.json")) if os.path.exists("../wh.json") else {}
def hist(gr,ro):
    """weighted past rates of the counting stats, majors then minors, shrunk, as gaps from that level's league"""
    d=load(gr).copy();d["TOF"]=d.BB+d.HBP+d.S
    if gr=="hitting": K=[("R","PA"),("RBI","PA"),("SB","TOF"),("CS","TOF"),("PA","G")]
    else: K=[("ER","PA"),("W","G"),("SV","G"),("HLD","G"),("PA","G"),("GS","G"),("OUTS","PA")]
    cs=sorted({c for k in K for c in k});isp=d.pos=="P";dd=d[isp if gr=="pitching" else ~isp]
    L=dd.groupby(["y","sp"])[cs].sum();g=d.groupby(["id","y","sp"])[cs].sum();gi={k:v for k,v in zip(g.index,g.values)};Li={k:v for k,v in zip(L.index,L.values)}
    out=[];ix={c:j for j,c in enumerate(cs)};LV2=[(1,),(11,12,13,14)]
    for i,y in zip(ro.id,ro.y):
        e=[]
        for a,b in K:
            k0={"PA":150,"G":15,"TOF":40}[b]
            for lv in LV2:
                n=x=0
                for t in range(3):
                    for s in lv:
                        v=gi.get((i,y-1-t,s));l=Li.get((y-1-t,s))
                        if v is None or l is None or not l[ix[b]]: continue
                        w=.6**t;n+=w*v[ix[b]];x+=w*(v[ix[a]]-v[ix[b]]*l[ix[a]]/l[ix[b]])
                e.append(x/(n+k0))
            v=gi.get((i,y-1,1));l=Li.get((y-1,1));e.append((v[ix[a]]-v[ix[b]]*l[ix[a]]/l[ix[b]])/(v[ix[b]]+k0) if v is not None else 0)
        for t in range(3):
            for lv in LV2:
                e.append(sum((gi[(i,y-1-t,s)][ix["G"]] if (i,y-1-t,s) in gi else 0) for s in lv))
                e.append(sum((gi[(i,y-1-t,s)][ix["PA"]] if (i,y-1-t,s) in gi else 0) for s in lv))
        e.append(1. if (y,i) in TEAM else 0.);out.append(e)
    return np.array(out,float)
def prep(gr):
    f=f"prep-{gr}.pkl"
    if os.path.exists(f): return pickle.load(open(f,"rb"))
    ro,A,cols,N,X,Y=DATA[gr];F,nm=F3[gr];nm=list(nm);H=hist(gr,ro);q=[n[:2] not in("m_","d_") for n in nm];O={c:o for g,c,o,_,_ in res if g==gr}
    Q=np.c_[F[:,q],comb(gr,ro),H,np.array([O[c]/np.std(O[c]) for c in COMP]).T];pickle.dump((ro,Q),open(f,"wb"));return ro,Q
def one(a):
    gr,st,ny,it,lf=a;ro,Q=prep(gr);yr=ro.y.values;tof=(ro.BB+ro.HBP+ro.S)
    num,den={"PA":(ro.PA,None),"BF":(ro.PA,None),"R/PA":(ro.R,ro.PA),"RBI/PA":(ro.get("RBI"),ro.PA),"SB/TOF":(ro.get("SB"),tof),"ER/BF":(ro.get("ER"),ro.PA),"W/G":(ro.get("W"),ro.G),"SV/G":(ro.get("SV"),ro.G),"HLD/G":(ro.get("HLD"),ro.G)}[st]
    y0=(num if den is None else (num/den.replace(0,np.nan)).fillna(0)).values.astype(float);w=np.ones(len(ro)) if den is None else den.values.astype(float);wt=ro.PA.values.astype(float);R={};P=np.zeros(len(ro))
    yy=y0.copy()
    if den is None: yy=np.where(yr==2020,y0*2.7,y0)
    else:
        for z in np.unique(yr): u=yr==z;yy[u]-=np.average(y0[u],weights=w[u]+1e-9)
    for y in range(2018,2027):
        tr=(yr<y)&(yr>=y-ny)&(w>0);te=yr==y
        p=np.mean([HGB(max_iter=it,learning_rate=.04,max_leaf_nodes=lf,min_samples_leaf=40,l2_regularization=20,max_features=.3,random_state=s).fit(Q[tr],yy[tr],sample_weight=w[tr]).predict(Q[te]) for s in range(3)],0)
        if den is None and y==2020: p=p/2.7
        P[te]=p;R[y]=np.sqrt(np.mean((p-y0[te])**2)) if den is None else wrmse(y0[te],p,wt[te])
    return gr,st,(ny,it,lf),R,P
if __name__=="__main__":
    for g in DATA: prep(g)
    J=[("hitting",s,8,it,lf) for s in("PA","R/PA","RBI/PA","SB/TOF") for it,lf in((120,8),(200,6))]+[("pitching",s,8,it,lf) for s in("BF","ER/BF","W/G","SV/G","HLD/G") for it,lf in((120,8),(200,6))]
    ys=[y for y in range(2018,2027) if y!=2020]
    with ProcessPoolExecutor(4) as ex:
        for gr,st,k,R,P in ex.map(one,J):
            pt="batting" if gr=="hitting" else "pitching";rf={s:round(np.mean([r["wla_rmse"] for y in ys for r in W[str(y)] if r["system"]==s and r["player_type"]==pt and r["stat"]==st]),4) for s in("Steamer","ZiPS","Aggregate")}
            print(st,k,round(np.mean([R[y] for y in ys]),4),rf,"| 25-26",round(np.mean([R[2025],R[2026]]),4),{s:round(np.mean([r["wla_rmse"] for y in(2025,2026) for r in W[str(y)] if r["system"]==s and r["player_type"]==pt and r["stat"]==st]),4) for s in("Steamer","ATC","Aggregate")},flush=True)
