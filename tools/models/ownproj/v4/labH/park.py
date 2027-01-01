# the parks put on by arithmetic (this year's club over the old ones), then the ridge / trees on what's left
import os
os.environ["OMP_NUM_THREADS"]="1";os.environ["OPENBLAS_NUM_THREADS"]="1"
from s5 import *
def pj(a):
    gr,c,mul=a;ro,Q=prep(gr);Y=DATA[gr][5];O=[o for g,cc,o,_,_ in res if g==gr and cc==c][0];yy,w,lg=Y[c];yr=ro.y.values;F,nm=F3[gr];nm=list(nm)
    j=list(COMP).index(c);pn=F[:,nm.index("pn"+c)]/20;po=F[:,nm.index("po"+c)]/20
    O=O+(lg+O)*(np.exp(mul*(pn-po))-1);fl=np.maximum(Q[yr>=2016].std(0)*.5,1e-6);o=O.copy()
    for y in range(2018,2027):
        te=yr==y;tr=(yr<y)&(yr>=2016);r=O[te]+ridge(Q[tr],(yy-O)[tr],w[tr],3000,fl)(Q[te]);t2=(yr<y)&(yr>=max(2013,y-9))&(w>0)
        g=O[te]+np.mean([HGB(max_iter=100,learning_rate=.04,max_leaf_nodes=6,min_samples_leaf=60,l2_regularization=30,max_features=.25,random_state=s).fit(Q[t2],(yy-O)[t2],sample_weight=w[t2]).predict(Q[te]) for s in range(2)],0);o[te]=(r+g)/2
    return gr,c,mul,o
if __name__=="__main__":
    import sys
    with ProcessPoolExecutor(3) as ex: R=list(ex.map(pj,[(g,c,m) for c in COMP for g in DATA for m in (1,)]))
    G={(g,c,m):o for g,c,m,o in R};pickle.dump(G,open("park.pkl","wb"));ys=[y for y in range(2018,2027) if y!=2020]
    for g in DATA:
        ro=DATA[g][0];yr=ro.y.values;Y=DATA[g][5];col=np.array([TEAM.get((y,i))==115 for i,y in zip(ro.id,ro.y)])
        for m in(1,):
            p=np.zeros(len(ro))
            for y in range(2018,2027): u=yr==y;p[u]=compose({c:(G[(g,c,m)]+Y[c][2])[u] for c in COMP},y)
            E={y:wrmse(ro.w.values[yr==y],p[yr==y],ro.PA.values[yr==y])*1e5 for y in ys};b=[np.average((p-ro.w.values)[(yr==y)&col],weights=ro.PA.values[(yr==y)&col])-np.average((p-ro.w.values)[yr==y],weights=ro.PA.values[yr==y]) for y in ys]
            print(g,m,round(np.mean(list(E.values())),1),"25-26",round((E[2025]+E[2026])/2,1),"Coors lean",round(np.mean(b)*1000,1))
