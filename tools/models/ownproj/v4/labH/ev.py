import os
os.environ["OMP_NUM_THREADS"]="1";os.environ["OPENBLAS_NUM_THREADS"]="1"
import json,pickle,numpy as np,pandas as pd
from base import wrmse,C
W=json.load(open("wh.json"));COMPS=["SO","BB","HBP","HR","S","D","T"];DEN={"SO":"PA","BB":"PA","HBP":"PA","HR":"BIP","S":"BIN","D":"BIN","T":"BIN"}
SEL=[2018,2019,2021,2022];LOOK=[2023,2024,2025,2026]
NMS={"wOBA":"wOBA","SO":"SO/PA","BB":"BB/PA","HBP":"HBP/PA","HR":"HR/BIP","BABIP":"BABIP","SB":"SB/TOF","R":"R/PA","RBI":"RBI/PA"}
def riv(s,st,y):
    v=[r["wla_rmse"] for r in W[str(y)] if r["system"]==s and r["player_type"]=="batting" and r["stat"]==NMS[st]];return v[0]*1e5 if v else np.nan
def compose(k,y):
    bip=1-k["SO"]-k["BB"]-k["HBP"];hr=k["HR"]*bip;bn=bip-hr
    if np.ndim(y)==0: z=C[y]
    else: z=np.array([C[t] for t in y]).T
    return z[0]*k["BB"]+z[1]*k["HBP"]+z[5]*hr+bn*(z[2]*k["S"]+z[3]*k["D"]+z[4]*k["T"])
def actual(ro):
    f=lambda a,b:(a/b.replace(0,np.nan)).fillna(0).values
    tof=ro.BB+ro.HBP+ro.S
    return {"wOBA":ro.w.values,"SO":f(ro.SO,ro.PA),"BB":f(ro.BB,ro.PA),"HBP":f(ro.HBP,ro.PA),"HR":f(ro.HR,ro.BIP),"BABIP":f(ro.S+ro.D+ro["T"],ro.BIP-ro.HR),"SB":f(ro.SB,tof),"R":f(ro.R,ro.PA),"RBI":f(ro.RBI,ro.PA)}
def score(ro,act,p,st,ys):
    yr=ro.y.values;return [wrmse(act[st][yr==y],p[yr==y],ro.PA.values[yr==y])*1e5 for y in ys]
