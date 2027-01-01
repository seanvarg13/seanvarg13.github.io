import requests,re,time,os
S=requests.Session();S.headers["User-Agent"]="season-stats-research/1.0 (generic client) curl"
T=[(675,"H",542992,"BURN|BERN|ANDY"),(695,"H",607111,"WILSON|JACOB")]
for b,k,i,n in T:
    K={"H":"Hitter","P":"Pitcher"}[k]
    for z in list(range(60,100)):
        r=S.get(f"https://eng.koreabaseball.com/Teams/PlayerInfo{K}/Summary.aspx?pcode={b}{z:02d}",timeout=30);time.sleep(.5)
        if r.status_code in(403,429): print("stopped",r.status_code);raise SystemExit
        t=re.sub("<[^>]+>"," ",r.text);m=re.search(r"Name\W+([A-Z][^\n\r]{2,40})",t)
        if m and re.search(n,m[1].upper()): print(i,f"{b}{z:02d}",m[1],flush=True);open(f"web/off/{i}-{b}{z:02d}-{k}.html","w").write(re.sub(r'value="[^"]{300,}"','',r.text));break
    else: print("none",i,flush=True)
