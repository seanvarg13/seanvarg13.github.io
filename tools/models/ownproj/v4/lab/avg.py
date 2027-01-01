from s5 import *
import sys
H=pickle.load(open("../labH/preds.pkl","rb"));G=pickle.load(open("park.pkl","rb"));ro=DATA["hitting"][0];yr=ro.y.values;Y=DATA["hitting"][5]
A={c:G[("hitting",c,1)]+Y[c][2] for c in COMP}
B={c:np.array([H.get((i,y),{}).get(c,np.nan) for i,y in zip(ro.id,ro.y)]) for c in COMP}
for c in COMP: B[c]=np.where(np.isnan(B[c]),A[c],B[c])
act={"wOBA":ro.w.values,"K":(ro.SO/ro.PA).values,"BB":(ro.BB/ro.PA).values,"HR":(ro.HR/ro.BIP.replace(0,np.nan)).fillna(0).values,"BABIP":((ro.S+ro.D+ro["T"])/(ro.BIP-ro.HR).replace(0,np.nan)).fillna(0).values};w=ro.PA.values
def sc(P,y):
    u=yr==y;k={c:P[c][u] for c in COMP};pr={"wOBA":compose(k,y),"K":k["SO"],"BB":k["BB"],"HR":k["HR"],"BABIP":k["S"]+k["D"]+k["T"]};f=1.0083 if y==2025 else 1
    return {s:wrmse(act[s][u],pr[s],w[u])*1e5*(f if s=="wOBA" else 1) for s in act}
M={"earlier":A,"spring model":B,"average":{c:(A[c]+B[c])/2 for c in COMP}}
dev=[2018,2019,2021,2022];test=[2023,2024,2025,2026]
ys=dev if sys.argv[1]=="dev" else dev+test
for m,P in M.items():
    S={y:sc(P,y) for y in ys}
    for s in act: print(m.ljust(13),s.ljust(6),"dev",round(np.mean([S[y][s] for y in dev]),1),*([] if sys.argv[1]=="dev" else ["all",round(np.mean([S[y][s] for y in ys]),1),"25-26",round((S[2025][s]+S[2026][s])/2,1)]))
