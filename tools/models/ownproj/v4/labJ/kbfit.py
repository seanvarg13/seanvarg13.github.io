import numpy as np,pandas as pd,json
b=pd.read_pickle("kb-h.pkl");p=pd.read_pickle("kb-p.pkl")
O={"PA":56732.,"SO":11054.,"BB":5319.,"HBP":838.,"HR":1366.,"S":13277-2259-202-1366.,"D":2259.,"T":202.,"ER":6606.}   # 2026 official totals
O["BIP"]=O["PA"]-O["SO"]-O["BB"]-O["HBP"];O["BIN"]=O["BIP"]-O["HR"];O["N"]=O["S"]+O["D"]+O["T"]
DEN={"SO":"PA","BB":"PA","HBP":"PA","HR":"BIP","S":"BIN","D":"BIN","T":"BIN","N":"BIN","ER":"PA"}
def fit(d,c,y0=2008,K=150):
    d=d[(d.y>=y0)&(d[DEN[c]]>0)];n=d[DEN[c]].values;x=d[c].values;pi,_=pd.factorize(d.id);yi=(d.y-y0).values;a=(d.y-d.by-28.5).fillna(0).values
    Y=yi.max()+1;L=np.full(Y,x.sum()/n.sum());T=np.ones(pi.max()+1);q=0.
    for _ in range(300):
        A=np.exp(q*a*a);e=n*L[yi]*A;k=K*L.mean();T=(np.bincount(pi,x)+k)/(np.bincount(pi,e)+k)
        L=np.bincount(yi,x)/np.bincount(yi,n*T[pi]*A)
        m=n*L[yi]*A*T[pi];q+=np.sum((x-m)*a*a)/np.sum(m*a**4)
    L=L*(O[c]/O[DEN[c]])/L[-1];return L
R={}
for c in DEN:
    f=[fit(b,c)] if c not in("ER",) else [];g=[fit(p,c)] if c in("SO","BB","HBP","HR","N","ER") else []
    R[c]=np.exp(np.mean([np.log(v) for v in f+g],0))
    R[c+"_h"]=f[0] if f else None;R[c+"_p"]=g[0] if g else None
t=pd.DataFrame({k:v for k,v in R.items() if v is not None},index=range(2008,2027));t.index.name="y"
t["HR_G"]=t.HR*(1-t.SO-t.BB-t.HBP)*39.3
if __name__=="__main__":
    t.to_csv("kbo-league-fit.csv");pd.set_option("display.width",250);print(t.round(4).to_string())
