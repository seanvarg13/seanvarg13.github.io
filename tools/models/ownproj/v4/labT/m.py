from feats import *
from sklearn.ensemble import HistGradientBoostingRegressor as HGB, ExtraTreesRegressor as ET
import warnings;warnings.filterwarnings("ignore")
RV=json.load(open("wh.json"))
def riv(pt,st,ys):
    o={}
    for s in("Steamer","Razzball","ATC","The BAT","Depth Charts","OOPSY"):
        v=[r["wla_rmse"] for y in ys for r in RV[str(y)] if r["system"]==s and r["player_type"]==pt and r["stat"]==st]
        if v: o[s]=(round(np.mean(v),4 if "/" in st else 1),len(v))
    return o
def sc2(y): return np.where(y==2020,2.7,1.)
def hgb(X,y,w,T,n=3,it=250,lr=.03,lf=8,ms=30,l2=20,mf=.25,loss="squared_error"):
    return np.mean([HGB(loss=loss,max_iter=it,learning_rate=lr,max_leaf_nodes=lf,min_samples_leaf=ms,l2_regularization=l2,max_features=mf,random_state=s).fit(X,y,sample_weight=w).predict(T) for s in range(n)],0)
def et(X,y,w,T,n=250,ms=4,mf=.35): return ET(n,min_samples_leaf=ms,max_features=mf,random_state=0).fit(np.nan_to_num(X,nan=-1),y,sample_weight=w).predict(np.nan_to_num(T,nan=-1))
def ridge(X,y,w,T,lam=300):
    X=np.nan_to_num(X,nan=0);T=np.nan_to_num(T,nan=0);lo,hi=np.percentile(X,[1,99],0);f=lambda Z:np.clip(Z,lo,hi);X=f(X);T=f(T);w=w/w.mean()
    mu=np.average(X,0,weights=w);sd=X.std(0)+1e-6;Z=(X-mu)/sd;ym=np.average(y,weights=w);b=np.linalg.solve((Z*w[:,None]).T@Z+lam*np.eye(Z.shape[1]),(Z*w[:,None]).T@(y-ym));return ((T-mu)/sd)@b+ym
def rm(a,p): return np.sqrt(np.mean((a-p)**2))
