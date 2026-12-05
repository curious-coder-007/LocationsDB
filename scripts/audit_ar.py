#!/usr/bin/env python3
"""Audit Ar_Name values in added_cities.csv and arabic_filled.csv.
Usage: audit_ar.py REPORT_DIR"""
import csv,re,collections,random,sys
D=sys.argv[1] if len(sys.argv)>1 else 'reports'
L=lambda f:list(csv.DictReader(open(f,encoding='utf-8')))
A=L(D+'/arabic_filled.csv');C=L(D+'/added_cities.csv')
PFX=r'(محافظة|ولاية|إقليم|اقليم|بلدية|مقاطعة|مدينة|قرية|بلدة)'
S={'filled':(A,'ar_added'),'added':(C,'ar')}
for nm,(R,k) in S.items():
    fl=collections.defaultdict(list)
    cnt=collections.Counter((r['country'],r[k]) for r in R if r[k])
    for r in R:
        v=r[k]
        if not v: continue
        if re.search('[()]',v):fl['paren'].append(r)
        if re.search('[A-Za-z0-9\u0660-\u0669]',v):fl['latin_digit'].append(r)
        if re.match(r'\s*(محافظة|ولاية|إقليم|اقليم|بلدية|مقاطعة)\s',v):fl['strict_prefix'].append(r)
        if re.match(r'\s*'+PFX+r'\s',v):fl['broad_prefix'].append(r)
        if len(v)>40:fl['long'].append(r)
        if re.search(r'[^\u0621-\u064A\u0671\s\-\']',v):fl['non_arabic_chars'].append(r)
        if re.search('[\u064B-\u0652\u0640]',v):fl['diacritics_tatweel'].append(r)
        if v!=v.strip() or '  ' in v:fl['space'].append(r)
        if len(v)<3:fl['short'].append(r)
        if cnt[(r['country'],v)]>1:fl['same_ar_twice_in_country'].append(r)
    print('==',nm,len(R),sum(1 for r in R if r[k]),{a:len(b) for a,b in fl.items()})
    for a,b in fl.items():
        print(' ',a)
        for r in b[:5]:print('    ',r['country'],r['city'],'|',r[k])
random.seed(1)
for cc in('EG','SA','MA','NG'):
    for nm,(R,k) in S.items():
        rows=[r for r in R if r['country']==cc and r[k]]
        print('##',cc,nm,len(rows))
        for r in random.sample(rows,min(10,len(rows))):print('   ',r['city'],'|',r[k])
