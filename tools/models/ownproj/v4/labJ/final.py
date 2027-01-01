# NPB / KBO lines translated and blended into labH's and labP's forecasts (PRIOR.md, fixed before any scoring).
# python final.py sel  -> tries the 9 allowed L / K0 pairs on 2018-22 only;  python final.py look L0 K0 L1 K1 -> writes preds-hit.pkl / preds-pit.pkl and scores every season
import sys,pickle,numpy as np,pandas as pd
sys.path.insert(0,"../lab");from base import C,wrmse
W=[1,.7,.49,.34,.24];SEL=[2018,2019,2021,2022];LOOK=[2023,2024,2025,2026]
DEN=dict(SO="PA",BB="PA",HBP="PA",HR="BIP",S="BIN",D="BIN",T="BIN",N="BIN")
#         a    b   d(KBO)  K   between sd
PR={"H":dict(SO=(.10,.8,.05,60,.18),BB=(-.15,.7,-.05,120,.25),HBP=(0,.5,0,240,.5),HR=(-.40,.5,-.05,170,.30),S=(-.02,.5,0,600,.06),D=(-.10,.4,0,600,.15),T=(0,.4,0,600,.5)),
    "P":dict(SO=(-.12,.8,-.05,70,.15),BB=(.12,.6,.05,170,.25),HBP=(0,.5,0,500,.4),HR=(.15,.3,.05,800,.2),N=(.02,.3,.01,2000,.05))}
SD=lambda c:(.03 if c in"SN" and c!="SO" else .10,.20,.02 if c in("S","N") else .05)
def den(d):
    d["BIP"]=d.PA-d.SO-d.BB-d.HBP;d["BIN"]=d.BIP-d.HR;d["N"]=d.S+d.D+d["T"] if "D" in d else d.N;return d
L=pd.read_csv("lines.csv");L=L[L.use==1];LG=pd.read_csv("leagues.csv").set_index(["lg","pool","y"])
AL={"H":pd.read_pickle("../labH/all-hitting.pkl"),"P":pd.read_pickle("../labH/all-pitching.pkl")};M={}
for g,d in AL.items():
    d=d[d.PA>0].copy();m=d[(d.sp==1)&((d.pos!="P") if g=="H" else (d.pos=="P"))];c=["PA","SO","BB","HBP","HR","S","D","T"]
    m=den(m.groupby(["id","y"])[c+(["ER"] if g=="P" else [])].sum());M[g]=(m,den(m.groupby("y")[c].sum()),d.assign(w=np.where(d.sp==1,1.,.5)))
def xrow(g,i,y):
    "his gap from his league there, window y-3..y-1; None if the rule doesn't list him"
    q=L[(L.pool==g)&(L.id==i)&(L.y<y)&(L.y>=y-3)]
    if not len(q) or not q["rule"].max(): return None
    w=np.array([W[y-1-v] for v in q.y]);o={"Na":float((w*q.PA).sum()),"k":float((w*q.PA*(q.lg=="KBO")).sum()/(w*q.PA).sum())}
    for c,(a,b,d,K,s) in PR[g].items():
        n=(w*q[DEN[c]]).sum();r=np.array([LG.loc[(l,g,v),c] for l,v in zip(q.lg,q.y)]);e=(w*q[DEN[c]]*r).sum();o[c]=float((w*q[c]).sum()-e)/(e+K*e/n)
    return o
ROWS={}
for g in"HP":
    m,l,_=M[g]
    for i in sorted(set(L[L.pool==g].id)):
        for y in range(2009,2027):
            x=xrow(g,i,y)
            if x: ROWS[g,i,y]=x
def factors(g,c,y):
    "posterior of a, b, d from listed players' MLB seasons before y"
    a,b,d,K,s=PR[g][c];m0=np.array([a,b,d]);P0=np.diag(1/np.array(SD(c))**2);m,l,_=M[g];A=P0.copy();v=P0@m0;n_=0
    T={}
    for (gg,i,t),x in ROWS.items():
        if gg==g and t<y and (i,t) in m.index: T.setdefault(i,[]).append((t,x))
    for i,q in T.items():
        X=[];R=[];V=[]
        for t,x in q:
            r=m.loc[(i,t)];n=r[DEN[c]];p=l.loc[t,c]/l.loc[t,DEN[c]]
            if n<=0: continue
            X.append([1,x[c],x["k"]]);R.append(r[c]/n/p-1);V.append((1-p)/(p*n))
        if X: X=np.array(X);S=np.linalg.inv(np.diag(V)+s*s);A+=X.T@S@X;v+=X.T@S@np.array(R);n_+=len(X)
    return np.linalg.solve(A,v),n_
def tr(g,i,y,F):
    x=ROWS[g,i,y];l=M[g][1].loc[y-1];return {c:max(0,(F[c][0]+F[c][1]*x[c]+F[c][2]*x["k"]+1)*l[c]/l[DEN[c]]) for c in PR[g]}
def base(g): return pickle.load(open("../labH/preds.pkl" if g=="H" else "../labP/preds.pkl","rb"))
MAP={"H":{c:c for c in PR["H"]},"P":dict(SO="SO/BF",BB="BB/BF",HBP="HBP/BF",HR="HR/BIP",N="BABIP")}
def comp(k,z,hv=None):
    bip=1-k["SO"]-k["BB"]-k["HBP"];hr=k["HR"]*bip;h=z[2]*k["S"]+z[3]*k["D"]+z[4]*k["T"] if hv is None else hv*k["N"];return z[0]*k["BB"]+z[1]*k["HBP"]+z[5]*hr+(bip-hr)*h
FC={}
def apply(g,T,La,K0,ys):
    T={k:dict(v) for k,v in T.items()};log=[]
    d=M[g][2];d=d[d.id.isin({i for gg,i,y in ROWS if gg==g})]
    for (gg,i,y),x in ROWS.items():
        if gg!=g or y not in ys or (i,y) not in T: continue
        if (g,y) not in FC: FC[g,y]={c:factors(g,c,y)[0] for c in PR[g]}
        q=d[(d.id==i)&(d.y<y)&(d.y>=y-5)];Nm=float((np.array([W[y-1-v] for v in q.y])*q.w*q.PA).sum());s=La*x["Na"]/(La*x["Na"]+Nm+K0)
        t=tr(g,i,y,FC[g,y]);p=T[i,y];mp=MAP[g];o={c:p[mp[c]] for c in PR[g]};n={c:(1-s)*o[c]+s*t[c] for c in o};z=C[max(y-1,2015)];hv=None
        if g=="P": l=M[g][1].loc[y-1];hv=(z[2]*l.S+z[3]*l.D+z[4]*l["T"])/(l.S+l.D+l["T"])
        dw=comp(n,z,hv)-comp(o,z,hv);log.append((i,y,round(s,2),x["Na"],Nm,p["wOBA"],dw))
        for c in n: p[mp[c]]=n[c]
        p["wOBA"]+=dw
        if g=="H": p["BABIP"]=p["S"]+p["D"]+p["T"]
        else: p["ER/BF"]+=.7*dw
    return T,log
ST={"H":["wOBA","SO","BB","HR","BABIP"],"P":["wOBA","SO/BF","BB/BF","HR/BIP","BABIP","ER/BF"]}
def actual(g,y,T):
    m=M[g][0];k=[a for a in T if a[1]==y and a in m.index];r=m.loc[k];z=C[y];w=r.PA.values;q=lambda a,b:(r[a]/r[b].replace(0,np.nan)).fillna(0).values
    A={"wOBA":((z[0]*r.BB+z[1]*r.HBP+z[2]*r.S+z[3]*r.D+z[4]*r["T"]+z[5]*r.HR)/r.PA).values,"SO":q("SO","PA"),"BB":q("BB","PA"),"HR":q("HR","BIP"),"BABIP":q("N","BIN")}
    A.update({"SO/BF":A["SO"],"BB/BF":A["BB"],"HR/BIP":A["HR"]})
    if g=="P": A["ER/BF"]=q("ER","PA")
    return k,w,A
def score(g,T,st,ys):
    o=[]
    for y in ys: k,w,A=actual(g,y,T);o.append(wrmse(A[st],np.array([T[a][st] for a in k]),w)*1e5*(1.0083 if y==2025 and st=="wOBA" else 1))
    return o
if __name__=="__main__":
    if sys.argv[1]=="sel":
        for g in"HP":
            T=base(g);b=score(g,T,"wOBA",SEL);print(g,"base",np.round(b,1),round(np.mean(b),2))
            for La in(.5,.7,1):
                for K0 in(50,100,300): U,_=apply(g,T,La,K0,SEL);s=score(g,U,"wOBA",SEL);print(g,La,K0,np.round(s,1),round(np.mean(s),2))
    else:
        v=[float(a) for a in sys.argv[2:6]];ys=SEL+LOOK if sys.argv[1]=="look" else SEL
        for g,(La,K0),f in(("H",v[:2],"preds-hit"),("P",v[2:],"preds-pit")):
            T=base(g);U,lo=apply(g,T,La,K0,range(2016,2027) if sys.argv[1]=="look" else SEL)
            if sys.argv[1]=="look": pickle.dump(U,open(f+".pkl","wb"));pickle.dump(lo,open(f+"-log.pkl","wb"))
            print("\n"+g,len(lo),"player-seasons moved",{y:sum(a[1]==y for a in lo) for y in ys})
            for st in ST[g]:
                a=np.array(score(g,T,st,ys));b=np.array(score(g,U,st,ys));print(st.ljust(7),"before",np.round(a).astype(int),"after",np.round(b).astype(int),"| 18-22",np.round([a[:4].mean(),b[:4].mean()],1),"| 23-26",np.round([a[4:].mean(),b[4:].mean()],1),"| 25-26",np.round([a[-2:].mean(),b[-2:].mean()],1))
            for y in(2018,2023,2026): print(g,y,{c:tuple(np.round(w,2)) for c,w in FC.get((g,y),{}).items()})
