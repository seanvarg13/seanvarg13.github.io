from ev import *
D,res=pickle.load(open("s1.pkl","rb"));ro,A,cols,N,X,Y=D["hitting"];G=pickle.load(open("park.pkl","rb"));act=actual(ro)
k={c:G[("hitting",c,1)]+Y[c][2] for c in COMPS};O={c:o+Y[c][2] for g,c,o,_,_ in res if g=="hitting"}
ys=SEL+LOOK
for nm,kk in(("park",k),("s1",O)):
    P={"wOBA":compose(kk,ro.y.values.clip(2015,2026)),"BABIP":kk["S"]+kk["D"]+kk["T"],**{c:kk[c] for c in("SO","BB","HBP","HR")}}
    for st in P:
        e=score(ro,act,P[st],st,ys);print(nm,st,"SEL %.1f"%np.mean(e[:4]),"all %.1f"%np.mean(e),[round(v) for v in e])
        if nm=="park":
            for s in("Steamer","ZiPS"): r=[riv(s,st,y) for y in ys];print("   ",s,"SEL %.1f"%np.mean(r[:4]),"all %.1f"%np.mean(r),[round(v) for v in r])
