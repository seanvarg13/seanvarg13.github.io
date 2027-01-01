import final as F
from ev import *
from sklearn.ensemble import HistGradientBoostingRegressor as HGB
from sklearn.linear_model import PoissonRegressor
ro,A,N,X,Y,O,O1,B=pickle.load(open("inputs.pkl","rb"));act=actual(ro);yr=ro.y.values;YS=[2016,2017]+SEL
k1=F.stage2(ro,O1,Y,B,F.ALL,1500,2009,F.TY);pickle.dump(k1,open("k1.pkl","wb"))
E=np.c_[tuple(k1[c]/np.std(O[c][yr<2016]) for c in COMPS)];TOF=(ro.BB+ro.HBP+ro.S).values.astype(float);w=TOF;num=ro.SB.values
LG={y:num[yr==y].sum()/w[yr==y].sum() for y in np.unique(yr)};lg=np.array([LG[y] for y in yr]);r=np.where(w>0,num/np.maximum(w,1),0)/lg
import sys
F.SPDV["sc"]=B["sc"];B.update(F.blocks3(ro));print({k:B[k].shape for k in("cnt","run")})
BL=("base","cnt","spr","od","sc","bats","pos","dr","club","lin","run");Q=np.hstack([E]+[B[x] for x in BL])
def f(t,p): e=score(ro,act,p,"SB",YS);print(t.ljust(26),"SEL %.1f"%np.mean(e[2:]),"6y %.1f"%np.mean(e),np.round(e),flush=True);return p
def walk(g):
    p=np.zeros(len(ro))
    for y in YS: tr=(yr<y)&(yr>=2012)&(w>0);te=yr==y;p[te]=LG[y-1]*np.maximum(g(y,tr,te),0)
    return p
def rg(lam,CL): 
    def g(y,tr,te): F.CL=CL;return 1+F.ridge(Q[tr],r[tr]-1,w[tr],lam,F.floor(Q,yr,y))(Q[te])
    return g
def hg(loss,it=120,lf=8,mf=.3,ms=40,l2=20):
    return lambda y,tr,te:np.mean([HGB(loss=loss,max_iter=it,learning_rate=.04,max_leaf_nodes=lf,min_samples_leaf=ms,l2_regularization=l2,max_features=mf,random_state=s,early_stopping=False).fit(Q[tr],r[tr],sample_weight=w[tr]).predict(Q[te]) for s in range(3)],0)
def pois(y,tr,te,al=.03):
    mu=Q[tr].mean(0);sd=np.maximum(Q[tr].std(0),F.floor(Q,yr,y));z=lambda a:((a-mu)/sd).clip(-5,5);return PoissonRegressor(alpha=al,max_iter=300).fit(z(Q[tr]),r[tr],sample_weight=w[tr]).predict(z(Q[te]))
print("Steamer",[riv("Steamer","SB",y) for y in YS],"ZiPS",[riv("ZiPS","SB",y) for y in YS])
a=f("ridge cl5",walk(rg(500,5)));a=f("ridge cl10",walk(rg(500,10)));a2=f("ridge cl10 1500",walk(rg(1500,10)));b=f("hgb",walk(hg("squared_error")));d=f("hgb 250 l5",walk(hg("squared_error",250,5)));dp=f("hgb p 250 l5",walk(hg("poisson",250,5)))
f("r+h",(a+b)/2);f("r+d",(a+d)/2);f("r+d+dp",(a+d+dp)/3);f(".4r .6d",.4*a+.6*d)
pickle.dump((a,b,d,dp),open("t10.pkl","wb"))
p=(a+d)/2
for y in(2022,):
    u=np.where(yr==y)[0];m=np.average(p[u],weights=ro.PA.values[u])-np.average(act["SB"][u],weights=ro.PA.values[u]);er=p[u]-act["SB"][u]-m;o=u[np.argsort(-er**2*ro.PA.values[u])[:12]]
    print([(ro.name.iloc[j],int(ro.PA.iloc[j]),round(p[j]-m,3),round(act["SB"][j],3)) for j in o])
