import sys,pickle,numpy as np
from myscore import *
a=pickle.load(open(W+"labP/preds.pkl","rb"));b=pickle.load(open(sys.argv[1],"rb"))
for y in sorted({k[1] for k in b}):
    k=[i for i in b if i[1]==y];miss=sum(1 for (i,yy) in a if yy==y and (i,y) not in b);print(y,len(k),"missing",miss)
    if y not in A: continue
    sa,sb=score(a,[y]),score(b,[y])
    for s in ST: u=np.array([a[i][s] for i in k]);v=np.array([b[i][s] for i in k]);print("  ",s.ljust(7),"r",round(np.corrcoef(u,v)[0,1],5),"max diff",round(abs((u-u.mean())-(v-v.mean())).max(),5),"score lab",round(sa[s,y],1),"this",round(sb[s,y],1))
