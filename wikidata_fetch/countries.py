import sys; sys.path.insert(0,'/tmp/wd'); import fetch
S='''SELECT ?code ?code3 ?num ?en ?ar ?cont WHERE { ?c wdt:P297 ?code . OPTIONAL{?c wdt:P298 ?code3} OPTIONAL{?c wdt:P299 ?num}
 ?c rdfs:label ?en FILTER(LANG(?en)="en") OPTIONAL{?c rdfs:label ?ar FILTER(LANG(?ar)="ar")}
 OPTIONAL{?c wdt:P30 ?k . ?k wdt:P298 ?cont}
 FILTER NOT EXISTS {?c wdt:P576 ?end} }'''
open('/tmp/wd/countries.csv','w',encoding='utf-8').write(fetch.q(S))
