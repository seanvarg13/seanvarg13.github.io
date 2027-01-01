from t1 import *
from sklearn.ensemble import HistGradientBoostingRegressor as HGB
import time
O1=padj(O);cat=lambda *b:np.hstack([B[x] for x in b])
bR=("base","O","sc","spr","sprx","od","dr","pt","rec","bats","win","scM")
def fitw(O,Q,lam,frm,wf):
    fl=np.maximum(Q[yr>=2016].std(0)*.5,1e-6);out={}
    for c in COMPS:
        yy,w,lg=Y[c];o=O[c].copy();w2=wf(w)
        for y in SEL: te=yr==y;tr=(yr<y)&(yr>=frm)&(w>0);o[te]=O[c][te]+ridge(Q[tr],(yy-O[c])[tr],w2[tr],lam,fl)(Q[te])
        out[c]=o
    return out
Q=cat(*bR);r0=fitw(O1,Q,1500,2009,lambda w:w);rep("ridge w",r0)
for k in(300,1000): rep(f"ridge w/(w+{k})",fitw(O1,Q,1500,2009,lambda w:w/(w+k)))
def fitg(O,Q,frm,it=100,lr=.04,lf=6,mf=.25,ns=2,l2=30,ms=60,wf=lambda w:w,base=None):
    out={}
    for c in COMPS:
        yy,w,lg=Y[c];o=O[c].copy();w2=wf(w)
        for y in SEL:
            te=yr==y;tr=(yr<y)&(yr>=frm)&(w>0)
            o[te]=O[c][te]+np.mean([HGB(max_iter=it,learning_rate=lr,max_leaf_nodes=lf,min_samples_leaf=ms,l2_regularization=l2,max_features=mf,random_state=s,early_stopping=False).fit(Q[tr],(yy-O[c])[tr],sample_weight=w2[tr]).predict(Q[te]) for s in range(ns)],0)
        out[c]=o
    return out
t0=time.time()
for nm,kw in {"g 100":{},"g 200":dict(it=200),"g f.1 150":dict(mf=.1,it=150),"g w/(w+500)":dict(wf=lambda w:w/(w+500)*300)}.items():
    g=fitg(O1,Q,2009,**kw);rep(nm,g);rep("   avg ridge",{c:(g[c]+r0[c])/2 for c in COMPS});print(round(time.time()-t0))
