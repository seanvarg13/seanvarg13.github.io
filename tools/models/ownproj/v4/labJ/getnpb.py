import subprocess,re,os,time
UA="season-stats-research/1.0 (generic client) curl"
def g(u,f):
    if os.path.exists(f) and os.path.getsize(f)>3000: return open(f,errors="replace").read()
    r=subprocess.run(["curl","-s","-m","30","-A",UA,"-o",f,"-w","%{http_code}",u],capture_output=True,text=True).stdout;time.sleep(.8)
    if r!="200": print(r,u,flush=True);os.path.exists(f) and os.remove(f);return ""
    return open(f,errors="replace").read()
for y in range(2006,2026):
    b=f"https://npb.jp/bis/{'eng/' if y>=2008 else ''}{y}/stats/"
    s=g(b,f"web/npb/{y}-index.html");L=sorted(set(re.findall(r"id[bp]1_[a-z]+\.html",s)))
    print(y,len(L),flush=True)
    for l in L: g(b+l,f"web/npb/{y}-{l}")
print("done")
