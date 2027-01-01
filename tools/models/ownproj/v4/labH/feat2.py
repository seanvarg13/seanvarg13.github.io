from t1 import *
from base import load
EC=["SO","BB","HBP","HR","S","D","T"]
def blocks2():
    R=len(ro);ids=ro.id.values;out={}
    # yearly rates, majors then minors
    Z=[]
    KK=dict(SO=100,BB=150,HBP=300,HR=150,S=400,D=300,T=400)
    for c in COMPS:
        k=KK[c];n,x=N[c],X[c];s=np.std(Y[c][0][Y[c][1]>200])
        for t in range(3): Z.append(x[:,t,0]/(n[:,t,0]+k)/s)
        for t in range(2): Z.append(x[:,t,1:].sum(1)/(n[:,t,1:].sum(1)+k)/s)
        Z.append(x[:,0,1]/(n[:,0,1]+k)/s);Z.append(x[:,:,0].sum(1)/(n[:,:,0].sum(1)+k)/s)
    out["yrs"]=np.array(Z).T
    # position from his latest season before this one (or this spring)
    d=load("hitting");L={}
    for y,i,p,pa in zip(d.y,d.id,d.pos,d.PA): L.setdefault((i,y),{}).setdefault(p,0);L[(i,y)][p]+=pa
    OP=json.load(open("opening.json"));SP={(y,i):p for y,g,i,t,p,s in OP["sp"] if g=="hitting"}
    G=["C","1B","2B","SS","3B","LF","CF","RF","DH"];Z=np.zeros((R,12));few=1/(1+A[:,:,0,7].sum(1)/600)
    for r,(i,y) in enumerate(zip(ids,yr)):
        p=None
        for t in(1,2,3):
            if (i,y-t) in L: p=max(L[(i,y-t)].items(),key=lambda z:z[1])[0];break
        p=p or SP.get((y,i))
        if p in("LF","RF","OF"): Z[r,5]=1
        elif p in G: Z[r,G.index(p)]=1
        Z[r,9]=(p in("C","SS","2B","CF"))*few[r];Z[r,10]=(p in("1B","LF","RF","DH","OF"))*few[r];Z[r,11]=(p=="C")*few[r]
    out["pos"]=Z
    # the order and starts last season
    LU={}
    for y in range(2015,2026):
        s=open(f"/home/user/seanvarg13.github.io/hist/lineups-{y}.js").read();i=s.index('"] = ')+5;LU[y]=json.loads(s[i:].strip().rstrip(";"))["p"]
    Z=np.zeros((R,7))
    for r,(i,y) in enumerate(zip(ids,yr)):
        v=(LU.get(y-1) or {}).get(str(i))
        if not v: continue
        g=v["gs"];sl=np.array(v["sl"]);n=sl.sum()
        if n: Z[r,0]=sl[2:5].sum()/(n+10);Z[r,1]=sl[6:].sum()/(n+10);Z[r,2]=sl[:2].sum()/(n+10)
        Z[r,3]=g/max(v["ar"],20);l=[q for q in v["last"]];Z[r,4]=np.mean([q>0 for q in l]) if l else 0;Z[r,5]=np.mean([1<q<=5 for q in l]) if l else 0
        a,b=v["vl"],v["vr"];Z[r,6]=(a[0]/(a[1]+5)-b[0]/(b[1]+5)) if b[1] and a[1] else 0
    out["lin"]=Z
    # interactions of age / record with the stage-1 rates
    ag=((ro.age.values-27)/5)[:,None];l3=B["base"][:,1:2];out["Oa"]=np.c_[B["O"]*ag,B["O"]*l3];return out
if __name__=="__main__":
    b2=blocks2();B.update(b2);pickle.dump(B,open("feat.pkl","wb"));print({k:v.shape for k,v in b2.items()},b2["pos"].mean(0))
