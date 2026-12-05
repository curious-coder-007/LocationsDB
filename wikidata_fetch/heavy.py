import sys,time,concurrent.futures as cf
sys.path.insert(0,'/tmp/wd'); import fetch
def one(cc):
    s=fetch.country_query(cc,int(__import__("os").environ.get("MP","5000"))).replace('FILTER(BOUND(?ar) || (BOUND(?pop) && ?pop >= '+__import__('os').environ.get('MP','5000')+'))','FILTER(BOUND(?pop) && ?pop >= '+__import__('os').environ.get('MP','5000')+')')
    try:
        o=fetch.q(s,tries=1); open(f'/tmp/wd/{cc}.csv','w',encoding='utf-8').write(o); return cc,o.count('\n')-1
    except Exception as e: return cc,'ERR '+str(e)[:40]
with cf.ThreadPoolExecutor(4) as ex: print(list(ex.map(one,sys.argv[1:])))
