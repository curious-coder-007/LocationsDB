import urllib.request, urllib.parse, json, sys, time, os, csv, io
UA = 'LocationsDB-rebuild/0.1 (Azkar-App research)'
CLS = 'wd:Q515 wd:Q3957 wd:Q532 wd:Q486972 wd:Q1549591 wd:Q5119 wd:Q15284 wd:Q202216'
def q(sparql, tries=3):
    for t in range(tries):
        try:
            req = urllib.request.Request('https://query.wikidata.org/sparql?' + urllib.parse.urlencode({'query': sparql}),
                                         headers={'Accept': 'text/csv', 'User-Agent': UA})
            return urllib.request.urlopen(req, timeout=55).read().decode('utf-8')
        except Exception as e:
            err = str(e)[:100]; time.sleep(5 * (t + 1))
    raise RuntimeError(err)
def country_query(cc, minpop):
    return f'''SELECT DISTINCT ?c ?en ?ar ?co ?pop WHERE {{
 ?country wdt:P297 "{cc}" . ?c wdt:P17 ?country ; wdt:P31 ?cls ; wdt:P625 ?co ; rdfs:label ?en .
 FILTER(LANG(?en)="en") VALUES ?cls {{ {CLS} }}
 OPTIONAL {{ ?c wdt:P1082 ?pop }} OPTIONAL {{ ?c rdfs:label ?ar FILTER(LANG(?ar)="ar") }}
 FILTER(BOUND(?ar) || (BOUND(?pop) && ?pop >= {minpop}))
}}'''
if __name__ == '__main__':
    cc = sys.argv[1]; minpop = int(sys.argv[2]) if len(sys.argv) > 2 else 1000
    t = time.time(); out = q(country_query(cc, minpop))
    open(f'{cc}.csv', 'w', encoding='utf-8').write(out)
    print(cc, out.count('\n') - 1, round(time.time() - t, 1), 's')
