from m import *
G={"status":["x_st"],"spring":["x_sg","x_spa","x_sk","x_sops","x_shr","x_spg","x_sgs","x_ssv","x_shd","x_sgf","x_sbf","x_sout","x_sog","x_skbb"],"last14":["x_qg","x_qpa","x_qgs","x_qbf","x_qog","x_qsv","x_qgf"],"jan40":["x_stj"],"tx":["x_itj","x_iarm","x_isurg","x_ileg","x_ilp","x_60","x_sgn","x_mil","x_des","x_opt","x_srco","x_pld","x_optd"],"talent":["x_tso","x_tbb","x_thr","x_th","x_txx","x_tn","x_tal"],"ends":["x_end1","x_end2","x_end3","x_jul1","x_jul2","x_odp"],"late":["x_l3g","x_l3gs","x_l3sv","x_l3h","x_l3gf","x_l3bf","x_l7sv","x_l7bf","x_l7gs","x_l7h","x_l3pa","x_l7pa","x_l7g"],"age/exp":["x_age","x_exp","x_draft","x_deb"]}
for gr in("hitting","pitching"):
    r=build(gr,"od");c=[k for k in r if k[:2]=="x_"];r=r[r.PA>0].reset_index(drop=True);y=r.y.values;t=r.PA.values*sc2(y);B=None
    for g,dr in [("none",[])]+list(G.items()):
        X=r[[k for k in c if k not in dr]].values.astype(float);e=[]
        for Y in(2018,2019,2021,2022):
            tr=y<Y;te=y==Y;e.append(rm(t[te],hgb(X[tr],t[tr],np.where(y==2020,.4,1.)[tr],X[te],2)))
        print(gr,"without",g,round(np.mean(e),2),flush=True)
