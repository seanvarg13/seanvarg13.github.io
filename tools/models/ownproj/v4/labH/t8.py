from t4 import *
D1=D0+[("pos",1),("Oa",1)];K1=go(O1,D1);P1=rep("D1",K1)
def slope(p,a,w): p=p-np.average(p,weights=w);a=a-np.average(a,weights=w);return (w*p*a).sum()/(w*p*p).sum()
PA=ro.PA.values;m0=B["base"][:,3]>0;l3=A[:,:3,0,7].sum(1);ag=ro.age.values;od=B["od"]
for nm,q in {"all":m0>-1,"no MLB before":m0,"1-300":(l3>0)&(l3<300),"300-900":(l3>=300)&(l3<900),"900+":l3>=900,"<25":ag<25,"25-28":(ag>=25)&(ag<29),"29-32":(ag>=29)&(ag<33),"33+":ag>=33,"no record":A[:,:,:,7].sum((1,2))<50,"RM":od[:,1]>0,"not on 40":od[:,3]>0,"IL":od[:,2]>0}.items():
    r=[];b=[]
    for y in SEL:
        u=(yr==y);e=P1["wOBA"]-act["wOBA"];e=e-np.average(e[u],weights=PA[u]);s=u&q;r.append((slope(P1["wOBA"][s],act["wOBA"][s],PA[s]),np.average(e[s],weights=PA[s])*1000,PA[s].sum()/PA[u].sum(),(e[s]**2*PA[s]).sum()/(e[u]**2*PA[u]).sum(),0.25*s.sum()/(e[u]**2*PA[u]).sum()))
    print(nm.ljust(14),"slope %.2f bias %.1f sharePA %.2f shareSE %.2f noise %.2f"%tuple(np.mean(r,0)),"bias by yr",np.round([z[1] for z in r],1))
for c in COMPS:
    yy,w,lg=Y[c];print(c,"slope",[round(slope(K1[c][yr==y],yy[yr==y],w[yr==y]),2) for y in SEL])
