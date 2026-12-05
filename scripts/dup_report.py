import sqlite3, sys, csv, math, re, unicodedata, collections
sys.argv=['x','','','','/tmp/rep']
exec(open('/tmp/build/build_additive.py').read().split("AR_BAD =")[0].split("ORIG, WD, OUT, REP")[0])  # imports
from collections import defaultdict
def fold(s):
    s=unicodedata.normalize('NFKD',s); return ''.join(c for c in s if not unicodedata.combining(c)).lower()
def norm(s): return re.sub(r"[^a-z0-9]","",fold(s))
def norm_core(s):
    t=re.sub(r"[`'\u2019]","",fold(s)); t=re.sub(r"\b(al|el|ad|as|ar|an|at|az|ash|ath)[ -]+","",t); return re.sub(r"[^a-z0-9]","",t)
def hav(a,b,c,d):
    p=math.pi/180; x=math.sin((c-a)*p/2)**2+math.cos(a*p)*math.cos(c*p)*math.sin((d-b)*p/2)**2; return 12742*math.asin(math.sqrt(x))
from difflib import SequenceMatcher
db=sqlite3.connect('/tmp/new_locations.db')
rows=db.execute("select locId,country,city,latitude,longitude,Ar_Name from cityd").fetchall()
by=defaultdict(list)
for r in rows: by[(r[1],norm(r[2]))].append(r)
ex=[]; removable=0
for k,l in by.items():
    if len(l)<2: continue
    seen=set()
    for a in l:
        if a[0] in seen: continue
        cl=[a]; seen.add(a[0]); ch=True
        while ch:
            ch=False
            for b in l:
                if b[0] in seen: continue
                if any(hav(x[3],x[4],b[3],b[4])<=25 for x in cl): cl.append(b); seen.add(b[0]); ch=True
        if len(cl)>1:
            removable+=len(cl)-1; ex.append((a[1],a[2],len(cl),' '.join(str(x[0]) for x in cl)))
w=csv.writer(open('/tmp/rep/duplicates_same_name.csv','w',newline='',encoding='utf-8')); w.writerow(['country','city','rows','locIds']); w.writerows(ex)
# near spellings: grid by 0.05 deg
g=defaultdict(list)
for r in rows: g[(r[1],int(r[3]*20),int(r[4]*20))].append(r)
near=[]
for (cc,x,y),l in g.items():
    cand=[]
    for dx in(0,1):
        for dy in(-1,0,1):
            cand+=g.get((cc,x+dx,y+dy),[])
    for a in l:
        na=norm_core(a[2])
        if len(na)<5: continue
        for b in cand:
            if b[0]<=a[0] or norm(a[2])==norm(b[2]): continue
            if hav(a[3],a[4],b[3],b[4])>3: continue
            nb=norm_core(b[2])
            sm=SequenceMatcher(None,na,nb)
            if sm.real_quick_ratio()<0.88 or sm.quick_ratio()<0.88: continue
            if sm.ratio()>=0.88: near.append((cc,a[2],b[2],round(hav(a[3],a[4],b[3],b[4]),2),a[0],b[0]))
near=list({(n[4],n[5]):n for n in near}.values())
w=csv.writer(open('/tmp/rep/duplicates_near_spelling.csv','w',newline='',encoding='utf-8')); w.writerow(['country','city_a','city_b','km','locId_a','locId_b']); w.writerows(near)
print('same-name clusters',len(ex),'extra rows',removable,'| near-spelling pairs',len(near))
print([n for n in near if n[0]=='SA'][:12])
