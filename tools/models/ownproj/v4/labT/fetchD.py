from fetchT import *
def dr_(y):
    d=J(f"{B}draft/{y}").get("drafts",{});o=[]
    for rd in d.get("rounds",[]):
        for p in rd.get("picks",[]):
            if p.get("person",{}).get("id"): o.append((p["person"]["id"],p.get("pickNumber"),p.get("signingBonus"),p.get("pickValue")))
    return o
if __name__=="__main__":
    for y in range(1998,2027):
        f=f"api/draft-{y}.json"
        if not os.path.exists(f): r=dr_(y);json.dump(r,open(f,"w"));print(y,len(r),sum(1 for x in r if x[2]),flush=True)
