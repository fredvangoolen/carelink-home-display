import re, sys
def blocks(t, key):
    out=[]; i=0
    pat=re.compile(r'\(' + key + r'\s')
    for m in pat.finditer(t):
        d=0
        for j in range(m.start(),len(t)):
            if t[j]=="(": d+=1
            elif t[j]==")":
                d-=1
                if d==0: out.append(t[m.start():j+1]); break
    return out
for f in sys.argv[1:]:
    t=open(f).read()
    print("==",f)
    for b in blocks(t[t.find("(nets"):],"net"):
        name=re.search(r'\(name "([^"]*)"',b).group(1)
        nodes=[]
        for nb in blocks(b,"node"):
            r=re.search(r'\(ref "([^"]+)"',nb).group(1); p=re.search(r'\(pin "([^"]+)"',nb).group(1)
            fn=re.search(r'\(pinfunction "([^"]+)"',nb)
            fn=fn.group(1).rsplit("_",1)[0] if fn else ""
            if r.startswith("#"): continue
            nodes.append(f"{r}.{p}" + (f"[{fn}]" if fn and fn not in (p,) else ""))
        print(f"  {name:28s} {' '.join(sorted(nodes))}")
