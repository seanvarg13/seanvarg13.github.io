import sys,os;sys.path.insert(0,P0:="/tmp/claude-0/s/323041956358/scratchpad/work/pj/crit2H/r");sys.path.insert(1,P0[:-2]);os.chdir(P0)
import final as F, score as Z
from ev import *
ro,A,N,X,Y,O,O1,B=pickle.load(open("inputs.pkl","rb"));yr=ro.y.values
# same metric on Whiffs' own 2025 weights (likeliest set matching their weighted and unweighted spread)
W25=(.6937,.7246,.8877,1.2624,1.6005,2.0642)
Y8=Z.Y8
def ev(P):
    pr={(int(i),int(y)):{s:float(P[s][j]) for s in("wOBA","SO","BB","HR","BABIP")} for j,(i,y) in enumerate(zip(ro.id,ro.y)) if y>=2016}
    return pr
def line(nm,K,sts=("wOBA","SO","BB","HR","BABIP")):
    pr=ev(F.compile_(ro,K,Y));o=[]
    for s in sts:
        e=[Z.sc(pr,y,s) for y in Y8]
        if s=="wOBA": 
            o.append("wOBA yrs %s"%[round(v) for v in e])
        o.append("%s %.0f/%.0f"%(s,np.mean(e),np.mean(e[-2:])))
    print(nm.ljust(34),*o,flush=True)
def run(nm,drop=(),b=None):
    a0=F.ALL,F.STAT;F.ALL=[x for x in a0[0] if x not in drop];F.STAT=[x for x in a0[1] if x not in drop]
    K,*_=F.rates(ro,O1,Y,b or B,Y8);F.ALL,F.STAT=a0;line(nm,K)
if __name__=="__main__":
    run("all")
    line("stage 1 only (no parks)",O);line("stage 1 + parks",O1)
    for nm,d in(("no spring",("spr","sprx")),("no Opening Day rosters",("od",)),("no draft",("dr",)),("no winter ball",("win",)),("no Savant/site columns",("sc","scM","pt","rec")),("no position",("pos",)),("no spring,OD,draft,winter",("spr","sprx","od","dr","win"))): run(nm,d)
