from s5 import *
NM={"hitting":{"SO":"SO/PA","BB":"BB/PA","HBP":"HBP/PA","HR":"HR/BIP"},"pitching":{"SO":"SO/BF","BB":"BB/BF","HBP":"HBP/BF","HR":"HR/BIP"}}
D1,r1=pickle.load(open("s1a.pkl","rb"))
def cjob(a):
    gr,c=a;ro,Q=prep(gr);_,A,cols,N,X,Y=DATA[gr];O=[o for g,cc,o,_,_ in res if g==gr and cc==c][0];yy,w,lg=Y[c];yr=ro.y.values
    r0=D1[gr][0];O1=[o for g,cc,o,_,_ in r1 if g==gr and cc==c][0];m1=dict(zip(zip(r0.id,r0.y,r0.team),O1));s1a=np.array([m1.get(k,np.nan) for k in zip(ro.id,ro.y,ro.team)])
    fl=np.maximum(Q[yr>=2016].std(0)*.5,1e-6);o={"s1a":s1a,"s1b":O.copy(),"rd":O.copy(),"gb":O.copy()}
    for y in range(2016,2027):
        te=yr==y;tr=(yr<y)&(yr>=2016)
        if y<2017: continue
        o["rd"][te]=O[te]+ridge(Q[tr],(yy-O)[tr],w[tr],3000,fl)(Q[te])
        t2=(yr<y)&(yr>=max(2012,y-9))&(w>0)
        o["gb"][te]=O[te]+np.mean([HGB(max_iter=100,learning_rate=.04,max_leaf_nodes=6,min_samples_leaf=60,l2_regularization=30,max_features=.25,random_state=s).fit(Q[t2],(yy-O)[t2],sample_weight=w[t2]).predict(Q[te]) for s in range(4)],0)
    return gr,c,o
if __name__=="__main__":
    for g in DATA: prep(g)
    with ProcessPoolExecutor(4) as ex: R=list(ex.map(cjob,[(g,c) for c in COMP for g in DATA]))
    pickle.dump(R,open("comp.pkl","wb"));G={(g,c):o for g,c,o in R};ys=[y for y in range(2018,2027) if y!=2020]
    MIX={"s1a":["s1a"],"rd":["rd"],"gb":["gb"],"rd+gb":["rd","gb"],"s1a+rd+gb":["s1a","rd","gb"],"s1a+rd+2gb":["s1a","rd","gb","gb"]}
    for g,pt in(("hitting","batting"),("pitching","pitching")):
        ro=DATA[g][0];yr=ro.y.values;Y=DATA[g][5];wt=ro.PA.values
        rf=lambda s,st,yy:round(np.mean([r["wla_rmse"] for y in yy for r in W[str(y)] if r["system"]==s and r["player_type"]==pt and r["stat"]==st])*1e5,1)
        mix={m:{c:np.mean([G[(g,c)][t] for t in ts],0)+Y[c][2] for c in COMP} for m,ts in MIX.items()}
        def line(nm,f,act):
            print(g[:3],nm)
            for m in MIX:
                e={y:wrmse(act[yr==y],f(mix[m],y),wt[yr==y])*1e5 for y in range(2018,2027)};print("   ",m.ljust(12),round(np.mean([e[y] for y in ys]),1),"| 18-24",round(np.mean([e[y] for y in ys if y<2025]),1),"| 25-26",round((e[2025]+e[2026])/2,1))
        def refs(st):
            for s in("Steamer","ZiPS","Aggregate"): print("      *",s.ljust(10),rf(s,st,ys),"| 18-24",rf(s,st,[y for y in ys if y<2025]),"| 25-26",rf(s,st,[2025,2026]))
        ro=ro.copy();line("wOBA",lambda k,y:compose({c:v[yr==y] for c,v in k.items()},y),ro.w.values);refs("wOBA")
        for c,st in NM[g].items():
            if c=="HBP": continue
            line(st,lambda k,y:k[c][yr==y],(ro[c]/ro[("PA" if c!="HR" else "BIP")].replace(0,np.nan)).fillna(0).values);refs(st)
        line("BABIP",lambda k,y:(k["S"]+k["D"]+k["T"])[yr==y],((ro.S+ro.D+ro["T"])/(ro.BIP-ro.HR).replace(0,np.nan)).fillna(0).values);refs("BABIP")
