import requests,re,time,os
S=requests.Session();S.headers["User-Agent"]="season-stats-research/1.0 (generic client) curl"
T=[(505,"P",592716,"SAMPSON"),(526,"P",623381,"PANNONE|NOMA|THOMAS"),(552,"P",608344,"IRVIN|COLE"),(555,"P",687941,"GAMBOA"),(555,"P",592826,"VELASQUEZ|VELAZ"),(675,"H",542992,"BURNS|ANDY"),(661,"P",571577,"COPELAND"),(695,"H",607111,"WILSON"),(606,"P",430638,"COLON|ROMAN")]
for b,k,i,n in T:
    K={"H":"Hitter","P":"Pitcher"}[k]
    for z in list(range(20,60))+list(range(0,20)):
        r=S.get(f"https://eng.koreabaseball.com/Teams/PlayerInfo{K}/Summary.aspx?pcode={b}{z:02d}",timeout=30);time.sleep(.5)
        if r.status_code in(403,429): print("stopped",r.status_code);raise SystemExit
        t=re.sub("<[^>]+>"," ",r.text);m=re.search(r"Name\W+([A-Z][^\n\r]{2,40})",t)
        if m and re.search(n,m[1].upper()): print(i,f"{b}{z:02d}",m[1],flush=True);open(f"web/off/{i}-{b}{z:02d}-{k}.html","w").write(re.sub(r'value="[^"]{300,}"','',r.text));break
    else: print("none",i,flush=True)
