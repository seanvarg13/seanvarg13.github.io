import final as F
from ev import *
from s2 import HF,sc
ro,A,N,X,Y,O,O1,B=pickle.load(open("inputs.pkl","rb"));act=actual(ro);yr=ro.y.values;YS=[2016,2017]+SEL
from t11 import rep
go=lambda bl,lam=1500,frm=2009,o=O1,hl=None:F.stage2(ro,o,Y,B,bl,lam,frm,YS,hl)
D=sc()["H"];use=[j for j,f in enumerate(HF) if f[:2]!="pk"]
def scv(k0,dec,lv=(("mlb",1),("aaa",.5),("aa",.4),("ap",.3),("a",.25)),nt=4):
    Z=np.zeros((len(ro),len(use)));W_=np.zeros_like(Z)
    for r,(i,y) in enumerate(zip(ro.id,yr)):
        for t in range(nt):
            for l,dd in lv:
                v=D.get((i,y-1-t,l))
                if v is None: continue
                x=v[1][use];q=~np.isnan(x);w=v[0]*dec**t*dd;Z[r,q]+=w*x[q];W_[r,q]+=w
    return Z/(W_+k0)
if __name__=="__main__":
    K1=go(F.ALL);rep("base",K1);A0=list(F.ALL)
    for k0,dec in((80,.65),(500,.65),(200,.45),(200,.85)):
        s=B["sc"],B["scM"];B["sc"]=scv(k0,dec);B["scM"]=scv(k0,dec,(("mlb",1),));rep(f"sc {k0} {dec}",go(A0));B["sc"],B["scM"]=s
    # interactions of contact quality with itself
    f=[h for h in HF if h[:2]!="pk"];S=B["sc"];g=lambda n:S[:,f.index(n)]
    B["nl"]=np.c_[g("brl")**2,g("ev90")**2,g("brl")*g("pullp"),g("ev90")*g("fb"),g("ev90")*g("pull"),g("brl")*g("whf"),g("k")**2,g("whf")**2,g("spd")*g("gb"),g("spd")*g("whf"),g("ev90")*g("ld"),g("spd")**2];rep("+nl",go(A0+["nl"]))
    # young/old change of quality with age
    a=B["base"][:,5:6];B["sa"]=S*a;rep("+sc*age",go(A0+["sa"]))
    # HR as a count on a log scale
    for lam in(300,1000):
        K=dict(K1);Q=np.hstack([B[x] for x in A0]);e,w,lg=Y["HR"];o=O1["HR"].copy();y0=(e+lg)
        for y in YS:
            tr=(yr<y)&(yr>=2009)&(w>0);te=yr==y;fl=F.floor(Q,yr,y);ww=w[tr];mu=np.average(Q[tr],axis=0,weights=ww);sd=np.maximum(np.sqrt(np.average((Q[tr]-mu)**2,axis=0,weights=ww)),fl);z=lambda q:np.c_[np.ones(len(q)),((q-mu)/sd).clip(-5,5)]
            Z,Zt=z(Q[tr]),z(Q[te]);of=np.log(np.maximum(lg+O1["HR"],.004));L1=np.array([Y["HR"][2][yr==t][0] for t in yr]) if 0 else lg;b=np.zeros(Z.shape[1]);R=np.eye(len(b))*lam;R[0,0]=0;c=y0[tr]*ww
            for it in range(6): m=ww*np.exp((of[tr]+Z@b).clip(-7,0));b=b+np.linalg.solve((Z*(m*1.)[:,None]).T@Z*(len(ww)/m.sum())+R,(Z.T@(c-m))*(len(ww)/m.sum())-R@b)
            o[te]=np.exp(of[te]+Zt@b)-lg[te]
        K["HR"]=o;rep(f"HR log {lam}",K);K["HR"]=(o+K1["HR"])/2;rep("   half",K)
