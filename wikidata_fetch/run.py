import sys, os, time, sqlite3, concurrent.futures as cf
sys.path.insert(0,'/tmp/wd'); import fetch
codes=[l.strip() for l in open('/tmp/wd/codes.txt') if l.strip()]
heavy=set(open('/tmp/wd/heavy.txt').read().split()) if os.path.exists('/tmp/wd/heavy.txt') else set()
todo=[c for c in codes if c not in heavy and ( not os.path.exists(f'/tmp/wd/{c}.csv') or os.path.getsize(f'/tmp/wd/{c}.csv')<10)]
T=time.time()
def one(cc):
    if time.time()-T>40: return None
    try:
        out=fetch.q(fetch.country_query(cc,1000),tries=1)
        open(f'/tmp/wd/{cc}.csv','w',encoding='utf-8').write(out); return (cc,out.count('\n')-1)
    except Exception as e:
        if 'timed out' in str(e): open('/tmp/wd/heavy.txt','a').write(cc+'\n')
        return (cc,'ERR '+str(e)[:40])
with cf.ThreadPoolExecutor(3) as ex:
    res=list(ex.map(one,todo))
print([r for r in res if r], 'remaining', len([c for c in codes if not os.path.exists(f'/tmp/wd/{c}.csv') or os.path.getsize(f'/tmp/wd/{c}.csv')<10]))
