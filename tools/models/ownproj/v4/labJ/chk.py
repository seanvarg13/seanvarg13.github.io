import final as f,pandas as pd,klist,pickle
NM={k:n for g in"HP" for k,n in zip(f.AL[g].id,f.AL[g].name)}
L=f.L
print({g:(sum(1 for k in f.ROWS if k[0]==g and (k[1],k[2]) in f.M[g][0].index),len({k[1] for k in f.ROWS if k[0]==g and (k[1],k[2]) in f.M[g][0].index})) for g in"HP"})
for g in"HP":
    T=f.base(g)
    for y in range(2018,2027): print(g,y,[NM.get(k[1]) for k in f.ROWS if k[0]==g and k[2]==y and (k[1],y) in T and (k[1],y) in f.M[g][0].index],"| not in preds",[NM.get(k[1]) for k in f.ROWS if k[0]==g and k[2]==y and (k[1],y) not in T and (k[1],y) in f.M[g][0].index])
have=set(L[L.lg=="KBO"].id)
print("KBO by years but no 100 PA/30 IP line:",[(a[0],a[2][-2:],a[3]) for a in klist.go()[0] if a[1] not in have and a[1] not in(605137,499864)])
