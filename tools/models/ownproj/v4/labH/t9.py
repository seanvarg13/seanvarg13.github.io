from t4 import *
from sklearn.ensemble import HistGradientBoostingRegressor as HGB, ExtraTreesRegressor as ET
import time
t0=time.time()
D1=D0+[("pos",1),("Oa",1)];K1=go(O1,D1,ys=range(2014,2023));rep("D1",K1)
mix=lambda *a:{c:sum(w*k[c] for w,k in a) for c in COMPS}
NS=[z for z in D1 if z[0] not in("sc","scM","pt","rec")];a=go(O1,NS,ys=range(2009,2023),frm=2008);K2=go(a,[z for z in D1 if z[0] in("base","O","sc","scM","pt","rec")],1500,frm=2016);rep("2step",K2);rep("D1+2step",mix((.5,K1),(.5,K2)))
K3=go(O1,D1,hl=4);rep("D1+2s+hl4",mix((1/3,K1),(1/3,K2),(1/3,K3)));
K4=go(O1,D1,4000);rep("lam4000",K4);rep("lam6000",go(O1,D1,6000))
base=mix((.5,K1),(.5,K2))
# trees on the ridge's own out-of-sample misses / on stage 1
Q=np.hstack([B[x] for x,_ in D1+[("yrs",1),("cnt",1),("lin",1)]]);KG={};KE={}
Q=np.hstack([Q,np.array([O1[c]/np.std(O[c]) for c in COMPS]).T])
for c in COMPS:
    yy,w,lg=Y[c];o=O1[c].copy();e=O1[c].copy()
    for y in SEL:
        te=yr==y;tr=(yr<y)&(yr>=2009)&(w>0);R=(yy-O1[c])[tr]
        o[te]+=np.mean([HGB(max_iter=150,learning_rate=.03,max_leaf_nodes=5,min_samples_leaf=80,l2_regularization=50,max_features=.15,random_state=s,early_stopping=False).fit(Q[tr],R,sample_weight=w[tr]).predict(Q[te]) for s in range(3)],0)
        e[te]+=ET(150,min_samples_leaf=15,max_features=.3,random_state=0,n_jobs=1).fit(Q[tr],R,sample_weight=w[tr]).predict(Q[te])
    KG[c]=o;KE[c]=e;print(c,round(time.time()-t0),flush=True)
pickle.dump((K1,K2,K3,KG,KE),open("t9.pkl","wb"))
rep("trees",KG);rep("ET",KE)
for w in(.15,.3): rep(f"base+{w} trees",mix((1-w,base),(w,KG)));rep(f"base+{w} ET",mix((1-w,base),(w,KE)));rep(f"base+{w} both",mix((1-w,base),(w/2,KE),(w/2,KG)))
