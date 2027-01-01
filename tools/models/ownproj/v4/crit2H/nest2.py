import sys;sys.path.insert(0,"/tmp/claude-0/s/323041956358/scratchpad/work/pj/crit2H/r");sys.path.insert(1,"/tmp/claude-0/s/323041956358/scratchpad/work/pj/crit2H")
import os;os.chdir(sys.path[0]);import final as F,score as Z
from ev import *
ro,A,N,X,Y,O,O1,B=pickle.load(open("inputs.pkl","rb"));act=actual(ro);yr=ro.y.values;YS=[2016,2017]+Z.Y8;sts=("wOBA","SO","BB","HR","BABIP");C_={}
for m in(0,.3,.6,1):
    o={c:O[c]+(O1[c]-O[c])*m/F.PM[c] for c in COMPS}
    for lam in(1000,1500,3000,6000):
        for frm in(2009,2013):
            P=F.compile_(ro,F.stage2(ro,o,Y,B,F.ALL,lam,frm,YS),Y);C_[(m,lam,frm)]={s:dict(zip(YS,score(ro,act,P[s],s,YS))) for s in sts}
for s in sts:
    pick={y:min(C_,key=lambda k:np.mean([C_[k][s][z] for z in YS if z<y])) for y in Z.Y8};e=[C_[pick[y]][s][y] for y in Z.Y8];g=[(C_[k][s][2025]+C_[k][s][2026])/2 for k in C_]
    print(s,"nested %.1f"%np.mean(e),"23-26 %.1f"%np.mean(e[-4:]),"25-26 %.1f"%np.mean(e[-2:]),[round(v) for v in e],"| 25-26 over grid %.1f-%.1f median %.1f"%(min(g),max(g),np.median(g)))
