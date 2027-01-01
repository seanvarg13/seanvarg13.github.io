from t4 import *
from sklearn.ensemble import HistGradientBoostingRegressor as HGB
import time
t0=time.time()
D1=D0+[("pos",1),("Oa",1)];K1=go(O1,D1,ys=range(2012,2023));E1=np.c_[tuple(K1[c]/np.std(O[c]) for c in COMPS)];PA=ro.PA.values.astype(float);TOF=(ro.BB+ro.HBP+ro.S).values.astype(float)
num={"SB":ro.SB.values,"R":ro.R.values,"RBI":ro.RBI.values};den={"SB":TOF,"R":PA,"RBI":PA}
LG={s:{y:num[s][yr==y].sum()/den[s][yr==y].sum() for y in np.unique(yr)} for s in num}
def model(st,bl,lam,frm=2012,ys=SEL,kind="r",rel=True,clip=None,it=120):
    Q=np.hstack([E1]+[B[x] for x in bl]);fl=np.maximum(Q[yr>=2016].std(0)*.5,1e-6);w=den[st];lg=np.array([LG[st][y] for y in yr]);f=np.where(w>0,num[st]/np.maximum(w,1),0);y0=f/lg-1;p=np.zeros(len(ro))
    for y in ys:
        tr=(yr<y)&(yr>=frm)&(w>0);te=yr==y
        q=ridge(Q[tr],y0[tr],w[tr],lam,fl)(Q[te]) if kind=="r" else np.mean([HGB(max_iter=it,learning_rate=.04,max_leaf_nodes=8,min_samples_leaf=40,l2_regularization=20,max_features=.3,random_state=s,early_stopping=False).fit(Q[tr],y0[tr],sample_weight=w[tr]).predict(Q[te]) for s in range(3)],0)
        p[te]=LG[st][y-1]*(1+q) if not clip else np.maximum(LG[st][y-1]*(1+q),0)
    return p
if __name__=="__main__":
    f=lambda t,p,st:print(st,t.ljust(28),"%.1f"%np.mean(score(ro,act,p,st,SEL)),np.round(score(ro,act,p,st,SEL)),flush=True)
    for st in("SB","R","RBI"):
        for s in("Steamer","ZiPS"): print(st,s,"%.1f"%np.mean([riv(s,st,y) for y in SEL]))
        bl=["base","cnt","spr","od","sc","bats","pos","dr","club","lin"];res={}
        for lam in(500,2000,6000): res[lam]=model(st,bl,lam,clip=1);f(f"ridge {lam}",res[lam],st)
        for x in("cnt","spr","sc","pos","dr","club","lin","od"): f("-"+x,model(st,[b for b in bl if b!=x],2000,clip=1),st)
        g=model(st,bl,0,kind="g",clip=1);f("hgb",g,st);f("avg",(g+res[2000])/2,st);print(round(time.time()-t0))
