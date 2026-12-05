import sqlite3, sys, time
# Re-runs the exact SQL the app issues (Country.getAll, City.getCitiesInCountry, City.getCityFromEngName,
# Country.getCountryFromCodeOrName) over every country / city shown in the UI.
con=sqlite3.connect(sys.argv[1]); t0=time.time()
for t in ('Countries','cityd'): assert con.execute("select name from sqlite_master where type='table' and name=?",(t,)).fetchone()
for order in ('Ar_Name','En_Name'): print('Country.getAll',order,len(con.execute(f"SELECT * FROM Countries ORDER BY {order} ASC").fetchall()))
countries=con.execute("SELECT Code,En_Name FROM Countries ORDER BY En_Name ASC").fetchall()
tot=fail=0; empty=[]
for code,en in countries:
    names=[r[0] for r in con.execute("SELECT city from cityd WHERE country=? GROUP BY city",(code,))]
    if not names: empty.append(code)
    tot+=len(names)
    import random; random.seed(1)
    for n in (names if len(names)<=15 else random.sample(names,15)):
        if not con.execute("SELECT * FROM cityd WHERE city = ? AND country = ?",(n,code)).fetchone(): fail+=1
print(f'countries listed={len(countries)} cities listed in UI (after GROUP BY city)={tot} city lookup failures (sample of up to 15 per country)={fail} countries with no cities={empty} secs={time.time()-t0:.1f}')
print({c:bool(con.execute("SELECT * FROM Countries WHERE Code = ?",(c,)).fetchone()) for c in ('NG','UA','HN','PY','UG','MM','EG','SA')})
