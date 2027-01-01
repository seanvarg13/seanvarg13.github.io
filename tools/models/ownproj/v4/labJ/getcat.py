import subprocess,re,os,time,html,json
UA="season-stats-research/1.0 (generic client) curl"
def g(u,f):
    if os.path.exists(f) and os.path.getsize(f)>3000: return open(f,errors="replace").read()
    for k in range(4):
        r=subprocess.run(["curl","-s","-m","30","-A",UA,"-o",f,"-w","%{http_code}",u],capture_output=True,text=True).stdout;time.sleep(1.2)
        if r=="200": return open(f,errors="replace").read()
        os.path.exists(f) and os.remove(f)
        if r=="429": time.sleep(4)
        else: break
    print(r,u,flush=True);return ""
if __name__=="__main__":
    out={}
    def walk(c,d=0):
        f="web/cat/"+re.sub(r"\W","_",c)+".html";u="https://en.wikipedia.org/wiki/"+c
        s=g(u,f);n=0
        while s:
            if d<9: pass
            a=s.find('id="mw-subcategories"');b=s.find('id="mw-pages"');e=s.find('id="catlinks"')
            if d<2 and a>0: 
                for x in re.findall(r'href="/wiki/(Category:[^"]+)"',s[a:b if b>0 else e]): walk(x,d+1)
            if b>0:
                for x,t in re.findall(r'href="/wiki/([^":]+)" title="([^"]+)"',s[b:e]): out.setdefault(html.unescape(t),[x,[]])[1].append(c)
            break
        for L in ("FMST" if "American_exp" in c else ""):
            s=g(u+"?from="+L,f.replace(".html","-"+L+".html"));b=s.find('id="mw-pages"');e=s.find('id="catlinks"')
            for x,t in re.findall(r'href="/wiki/([^":]+)" title="([^"]+)"',s[b:e]): out.setdefault(html.unescape(t),[x,[]])[1].append(c)
    import sys
    for c in sys.argv[1:]: walk(c)
    json.dump(out,open("web/cat/out.json","w"));print(len(out))
