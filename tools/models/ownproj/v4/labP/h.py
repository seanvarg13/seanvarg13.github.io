from newf import *
XN,NN=build();F,nm=F3["pitching"];nm=list(nm);Y=DATA["pitching"][5];wt=ro.PA.values.astype(float)
SC=[j for j in range(Q0.shape[1])]
O0={c:o for g,c,o,_,_ in res if g=="pitching"};OP={};LGP={}
for c in COMP:
    m=dict(zip(yr,Y[c][2]));lg=LGP[c]=np.array([m.get(y-1,m[y]) for y in yr]);   # last season's league, never this one's
    OP[c]=O0[c]+(lg+O0[c])*(np.exp((F[:,nm.index("pn"+c)]-F[:,nm.index("po"+c)])/20)-1)
DEV=[2017,2018,2019,2021,2022]
LD=("xstrk","xwhfa","xosw","swhf","sbb","pwhf","pbb","sloc","pitch")   # columns from later-trained models
qn=[n for n in nm if n[:2] not in("m_","d_")]+["C_"+f for f in PF]
qn+=["H%d"%i for i in range(Q0.shape[1]-len(qn)-7)]+["O_"+c for c in COMP]
CLEAN=np.array([n.split("_",1)[-1] not in LD and n not in("wt","wm") for n in qn])   # wt: today's listed weight, not that year's
qn=np.array(qn);NNa=np.array(NN)
def rf(st,ys,s="Steamer"): return round(np.mean([r["wla_rmse"] for y in ys for r in W[str(y)] if r["system"]==s and r["player_type"]=="pitching" and r["stat"]==st])*1e5,1)
def score(act,P,ys=DEV): return [wrmse(act[yr==y],P[yr==y],wt[yr==y])*1e5 for y in ys]
ACT={"SO":Y["SO"][0],"BB":Y["BB"][0],"HR":Y["HR"][0],"wOBA":ro.w.values,"ER":(ro.ER/ro.PA.replace(0,np.nan)).fillna(0).values}
SN={"SO":"SO/BF","BB":"BB/BF","HR":"HR/BIP","wOBA":"wOBA","ER":"ER/BF"}
def gb(X,t,w,ys=DEV,ny=9,it=100,lr=.04,lf=6,ms=60,l2=30,mf=.25,ns=4,y0=2013,loss="squared_error"):
    o=np.zeros(R)
    for y in ys:
        te=yr==y;tr=(yr<y)&(yr>=max(y0,y-ny))&(w>0)
        o[te]=np.mean([HGB(max_iter=it,learning_rate=lr,max_leaf_nodes=lf,min_samples_leaf=ms,l2_regularization=l2,max_features=mf,random_state=s).fit(X[tr],t[tr],sample_weight=w[tr]).predict(X[te]) for s in range(ns)],0)
    return o
def rd(X,t,w,ys=DEV,lam=3000,y0=2016,ny=20):
    X=np.where(np.isnan(X),0,X);o=np.zeros(R);f=np.maximum(X[yr>=2016].std(0)*.5,1e-6)
    for y in ys:
        te=yr==y;tr=(yr<y)&(yr>=max(y0,y-ny));o[te]=ridge(X[tr],t[tr],w[tr],lam,f)(X[te])
    return o
def P_(tag,st,P,ys=DEV):
    e=score(ACT[st],P,ys);print(st.ljust(5),tag.ljust(26),round(np.mean(e),1),[round(x) for x in e],"Steamer",rf(SN[st],ys),flush=True);return np.mean(e)
