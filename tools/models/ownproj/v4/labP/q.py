from s5 import *
ro,Q=prep("pitching");yr=ro.y.values
print(ro.columns.tolist(),Q.shape,len(ro));print(ro.groupby("y").size())
P=pd.read_pickle("park.pkl") if 0 else pickle.load(open("park.pkl","rb"));print(P.keys())
print(ro[["HR","BIP","PA","ER"]].groupby(ro.y).sum())
DM=[2018,2019,2021,2022];Y=DATA["pitching"][5]
for s in("ER/BF","HR/BIP","wOBA","SO/BF","BB/BF"): print(s,{y:{r["system"][:5]:round(r["wla_rmse"]*1e5) for r in W[str(y)] if r["player_type"]=="pitching" and r["stat"]==s and r["system"] in("Steamer","ZiPS","Aggregate")} for y in range(2016,2027)},[r["n_players"] for y in DM for r in W[str(y)] if r["player_type"]=="pitching" and r["stat"]==s and r["system"]=="Steamer"])
for c in("SO","BB","HR"):
    print(c,[round(wrmse(Y[c][0][yr==y],P[("pitching",c,1)][yr==y],ro.PA.values[yr==y])*1e5) for y in DM])
p=pickle.load(open("pt-out.pkl","rb"));print(type(p), list(p)[:5] if hasattr(p,'__iter__') else '')
