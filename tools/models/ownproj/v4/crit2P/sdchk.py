from myscore import *
WH=json.load(open(W+"labP/wh.json"))
w_=json.load(open(W+"raw/2025-1-pitching.json"))
for st in ST+["HBP/BF","BABIP"]:
    for y in YS:
        v=[]
        for r in WH[str(y)]:
            if r["player_type"]=="pitching" and r["stat"]==st and r.get("wla_r_squared",0)>0.02: v.append(r["wla_rmse"]/(1-r["wla_r_squared"])**.5*1e5)
        if st in ST: x=np.array([A[y][0][i][st] for i in A[y][0]]);w=np.array([A[y][0][i]["w"] for i in A[y][0]]);m=(x*w).sum()/w.sum();s=((w*(x-m)**2).sum()/w.sum())**.5*1e5
        else: continue
        print(st,y,"ours",round(s,1),"implied",[round(min(v),1),round(max(v),1)] if v else None,len(v))
