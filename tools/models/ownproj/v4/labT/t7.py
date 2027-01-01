from st4 import *
ys=(2018,2019,2021,2022);E={};VER="od"
for Y in ys:
    R=build("pitching",VER);c=[k for k in R if k[:2]=="x_"];r,X=mat("pitching",VER,Y);nm=c+list(teamf("pitching",VER,Y))+[f"c{i}" for i in range(7)]+list(shf(VER,Y))+[f"p{i}" for i in range(11)]
    y=r.y.values;pa=r.PA.values;tr=y<Y;te=y==Y;t=r.tSV.values/r.G.values;tt=t.copy()
    for z in np.unique(y[tr]): u=y==z;tt[u]-=np.average(t[u],weights=pa[u])
    a=lambda n,p:E.setdefault(n,[]).append(wr(t[te],p,pa[te])*1e4)
    cp=[i for i,n in enumerate(nm) if n[:2] in("h_","t_") or "sv" in n.lower() or n in("x_st","x_age","x_sgf","x_qgf","x_sg","x_sgs","x_sh1","x_G1","x_hdg1","x_HLD1","x_l3h","x_l3gf","x_tal","x_tso","x_bfg1","x_cbf","x_wPA","x_moved","x_sgn","x_mil","x_mgs1","p1","p2")]
    hs=nm.index("h_s")
    P0=et(X[tr],tt[tr],pa[tr],X[te],300,ms=5);a("all",P0)
    P1=et(X[tr][:,cp],tt[tr],pa[tr],X[te][:,cp],300,ms=5,mf=.35);a("compact",P1);a("compact ms10",et(X[tr][:,cp],tt[tr],pa[tr],X[te][:,cp],300,ms=10,mf=.35));a("compact+all",(P0+P1)/2)
    P3=et(X[tr][:,cp],tt[tr],pa[tr]*.9**(Y-y[tr]),X[te][:,cp],300,ms=5);a("compact recency",P3)
    w=np.minimum(pa[tr],300);a("compact w cap300",et(X[tr][:,cp],tt[tr],w,X[te][:,cp],300,ms=5))
    ri=ridge(X[tr][:,cp],tt[tr],pa[tr],X[te][:,cp],100);a("ri compact",ri);h=hgb(X[tr][:,cp],tt[tr],pa[tr],X[te][:,cp],3,150,.03,6,40);a("hgb compact",h);a("6/2/2 compact",.6*P1+.2*h+.2*ri);a("all+622c",.5*P0+.3*P1+.1*h+.1*ri)
for k,v in E.items(): print(k,round(np.mean(v),1),[round(float(z),1) for z in v],flush=True)
