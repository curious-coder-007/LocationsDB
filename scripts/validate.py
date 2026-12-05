import sqlite3, re, sys, collections
o=sqlite3.connect('orig_locations.db'); n=sqlite3.connect('new_locations.db')
q=lambda c,s:c.execute(s).fetchall()
ok=True
def chk(name,cond,detail=''):
    global ok; ok&=bool(cond); print(('PASS ' if cond else 'FAIL ')+name,detail)
print('schema same:', q(o,"select sql from sqlite_master where type='table' order by name")==q(n,"select sql from sqlite_master where type='table' order by name"))
chk('integrity_check', q(n,"pragma integrity_check")==[('ok',)])
oc={r[0]:r for r in q(o,"select locId,country,city,latitude,longitude,time_zone,Ar_Name from cityd")}
nc={r[0]:r for r in q(n,"select locId,country,city,latitude,longitude,time_zone,Ar_Name from cityd")}
chk('no original row deleted', set(oc)<=set(nc), f'{len(oc)} -> {len(nc)}')
chg=[k for k in oc if oc[k][:6]!=nc[k][:6]]
chk('no original (country,city,lat,lon,tz) changed', not chg, len(chg))
arch=[k for k in oc if oc[k][6]!=nc[k][6]]
chk('Ar_Name only changed where it was empty', all(not (oc[k][6] or '').strip() for k in arch), f'{len(arch)} filled')
occ={r[0]:r for r in q(o,"select * from Countries")}; ncc={r[0]:r for r in q(n,"select * from Countries")}
chk('Countries: originals identical', all(occ[k]==ncc[k] for k in occ), f'{len(occ)} -> {len(ncc)}')
orph=q(n,"select country,count(*) from cityd where country not in (select Code from Countries) group by 1")
chk('every cityd.country has a Countries row', not orph, orph)
nocity=q(n,"select Code,En_Name from Countries where Code not in (select distinct country from cityd)")
print('INFO countries with no cities:',nocity)
ids=q(n,"select count(*),count(distinct locId) from cityd")[0]; chk('locId unique',ids[0]==ids[1])
new=[r for k,r in nc.items() if k not in oc]
bad=[r for r in new if not re.fullmatch(r"[A-Za-z\u00C0-\u024F0-9 '\-.`()]+",r[2])]
chk('new English names clean Latin (no mojibake)', not bad, bad[:3])
badar=[r for r in nc.values() if r[6] and not re.fullmatch(r"[\u0600-\u06FF\u0750-\u077F ()\-.0-9]+",r[6]) and r[0] not in oc]
chk('new Arabic names are Arabic-only', not badar)
arfilled=[nc[k] for k in arch]
badar2=[r for r in arfilled if not re.fullmatch(r"[\u0600-\u06FF\u0750-\u077F ()\-.0-9]+",r[6])]
chk('filled Arabic names are Arabic-only', not badar2)
chk('coords in range', not q(n,"select 1 from cityd where abs(latitude)>90 or abs(longitude)>180 limit 1"))
chk('new (country,city) pairs not already in original', not (set((r[1],r[2].lower()) for r in new)&set((r[1],r[2].lower()) for r in oc.values())))
print('--- app queries (exact SQL from Country.java / City.java) ---')
for code in ('NG','UA','HN','PY','UG','MM'):
    c=q(n,f"SELECT * FROM Countries WHERE Code = '{code}'"); k=q(n,f"SELECT * from cityd WHERE country='{code}' GROUP BY city;")
    print(code, c[0][2], c[0][9], 'cities:',len(k))
print('getCountryFromCodeOrName("NG"):',q(n,"SELECT * FROM Countries WHERE Code = 'NG'")[0][:3])
print('getCityFromEngName(Benin-city,NG):',q(n,"SELECT * FROM cityd WHERE city = 'Benin-city' AND country = 'NG'"))
print('Marsa Alam:',q(n,"SELECT country,city,latitude,longitude,time_zone,Ar_Name FROM cityd WHERE city='Marsa Alam' AND country='EG'"))
print('Hafar:',q(n,"SELECT country,city,latitude,longitude,time_zone,Ar_Name FROM cityd WHERE city LIKE 'Hafar%'"))
print('sorted en list head', [r[2] for r in q(n,"SELECT * FROM Countries ORDER BY En_Name ASC")][:3], 'ar order ok', len(q(n,"SELECT * FROM Countries ORDER BY Ar_Name ASC")))
print('Ar_Name null in Countries:',q(n,"select Code,En_Name from Countries where Ar_Name is null or Ar_Name=''"))
print('EG cities',q(o,"select count(*) from cityd where country='EG'"),'->',q(n,"select count(*) from cityd where country='EG'"),'SA',q(o,"select count(*) from cityd where country='SA'"),'->',q(n,"select count(*) from cityd where country='SA'"))
print('size', __import__('os').path.getsize('orig_locations.db'),'->',__import__('os').path.getsize('new_locations.db'))
print('ALL PASS' if ok else 'SOME FAIL')
