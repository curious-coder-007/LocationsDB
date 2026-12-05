#!/usr/bin/env python3
"""Additive rebuild of LocationsDB locations.db using Wikidata (CC0).

Rules (decided by the maintainer):
  * schema unchanged
  * NO existing row is deleted or renamed; existing coordinates/time_zone untouched
  * only: (1) add missing Countries rows, (2) add missing cities,
          (3) fill EMPTY Ar_Name on existing rows
Inputs : original locations.db, wd/*.csv (per-country Wikidata SPARQL results),
         wd/countries.csv (Wikidata country list)
Usage  : build_additive.py ORIG_DB WD_DIR OUT_DB REPORT_DIR
"""
import sqlite3, sys, os, re, csv, json, math, shutil, unicodedata, statistics
from collections import defaultdict
from difflib import SequenceMatcher

ORIG, WD, OUT, REP = sys.argv[1:5]
os.makedirs(REP, exist_ok=True)
MIN_POP = 1000          # a city is added only if Wikidata gives population >= this
STATS = {}

def fold(s):
    s = unicodedata.normalize('NFKD', s)
    return ''.join(c for c in s if not unicodedata.combining(c)).lower()

def norm(s):
    return re.sub(r"[^a-z0-9]", "", fold(s))

def norm_core(s):
    t = re.sub(r"[`'\u2019]", "", fold(s))
    t = re.sub(r"\b(al|el|ad|as|ar|an|at|az|ash|ath)[ -]+", "", t)
    return re.sub(r"[^a-z0-9]", "", t)

def hav(a, b, c, d):
    p = math.pi / 180
    x = math.sin((c - a) * p / 2) ** 2 + math.cos(a * p) * math.cos(c * p) * math.sin((d - b) * p / 2) ** 2
    return 12742 * math.asin(math.sqrt(x))

def sim(a, b):
    if not a or not b:
        return 0.0
    sm = SequenceMatcher(None, a, b)
    if sm.real_quick_ratio() < 0.6 or sm.quick_ratio() < 0.6:
        return 0.0
    return sm.ratio()

class Grid:
    def __init__(self):
        self.g = defaultdict(list)
    def add(self, cc, lat, lon, o):
        self.g[(cc, math.floor(lat * 10), math.floor(lon * 10))].append((lat, lon, o))
    def near(self, cc, lat, lon, km):
        r = min(8, int(km / 11.1 / max(0.2, math.cos(math.radians(lat)))) + 1)
        cx, cy = math.floor(lat * 10), math.floor(lon * 10)
        out = []
        for dx in range(-r, r + 1):
            for dy in range(-r, r + 1):
                for la, lo, o in self.g.get((cc, cx + dx, cy + dy), ()):
                    d = hav(lat, lon, la, lo)
                    if d <= km:
                        out.append((d, o))
        out.sort(key=lambda t: t[0])
        return out

AR_BAD = re.compile(r"[\u060C,،;:]")
AR_OK = re.compile(r"^[\u0600-\u06FF\u0750-\u077F ()\-.0-9]+$")
LATIN_OK = re.compile(r"^[A-Za-z\u00C0-\u024F0-9 '\-.`()]+$")
POINT = re.compile(r"Point\(([-0-9.eE]+) ([-0-9.eE]+)\)")


# ---- Arabic label cleaning (audit 2026-12-05) ----
_HARAKAT = re.compile(r"[\u0640\u064B-\u065F\u0670]")
_PERSIAN_ONLY = re.compile(r"[\u067E\u0686\u0698\u06AF\u06D5\u06C0\u06F0-\u06F9\u0660-\u0669]")
_ADMIN_PFX = re.compile(r"^(\u0645\u062d\u0627\u0641\u0638\u0629|\u0648\u0644\u0627\u064a\u0629|\u0625\u0642\u0644\u064a\u0645|\u0627\u0642\u0644\u064a\u0645|\u0628\u0644\u062f\u064a\u0629|\u0645\u0642\u0627\u0637\u0639\u0629) ")
_TYPE_PFX = re.compile(r"^(\u0645\u062f\u064a\u0646\u0629|\u0642\u0631\u064a\u0629|\u0628\u0644\u062f\u0629) ")
_EN_KEEP = re.compile(r"city|town|village|madina|medina|qaryat|qarya|balda", re.I)
def clean_ar(ar, en=''):
    """Strip disambiguation/admin prefixes; return '' rather than keep a bad label."""
    if not ar:
        return ''
    ar = _HARAKAT.sub('', ar)
    ar = ar.replace('\u06CC', '\u064A').replace('\u06A9', '\u0643').replace('\u0649\u0640', '\u064A')
    ar = re.sub(r"\s*\([^)]*\)?\s*$", '', ar)      # trailing (disambiguation)
    ar = re.sub(r"\s+", ' ', ar).strip()
    if '(' in ar or ')' in ar or _PERSIAN_ONLY.search(ar):
        return ''
    m = _ADMIN_PFX.match(ar)
    if m and len(ar) > len(m.group(0)) + 1:
        ar = ar[len(m.group(0)):]
    m = _TYPE_PFX.match(ar)
    if m and not _EN_KEEP.search(en or '') and len(ar) > len(m.group(0)) + 1:
        ar = ar[len(m.group(0)):]
    if not re.match(r"^[\u0621-\u064A\u0671 \-]+$", ar) or len(ar) < 2 or len(ar) > 40:
        return ''
    return ar

shutil.copy(ORIG, OUT)
db = sqlite3.connect(OUT)
db.row_factory = sqlite3.Row
orig_cities = [dict(r) for r in db.execute("SELECT * FROM cityd ORDER BY locId")]
orig_countries = {r['Code']: dict(r) for r in db.execute("SELECT * FROM Countries")}
STATS['before'] = dict(cities=len(orig_cities), countries=len(orig_countries),
                       cities_with_arabic=sum(1 for c in orig_cities if (c['Ar_Name'] or '').strip()))

# ---------- load Wikidata ----------
wd = defaultdict(dict)            # cc -> qid -> item
for fn in sorted(os.listdir(WD)):
    if not fn.endswith('.csv') or fn == 'countries.csv' or len(fn) != 6:
        continue
    cc = fn[:2]
    with open(os.path.join(WD, fn), encoding='utf-8', newline='') as f:
        for r in csv.DictReader(f):
            m = POINT.match(r.get('co', ''))
            if not m:
                continue
            qid = r['c'].rsplit('/', 1)[-1]
            lon, lat = float(m.group(1)), float(m.group(2))
            en = (r.get('en') or '').strip()
            ar = (r.get('ar') or '').strip()
            pop = float(r['pop']) if r.get('pop') else 0
            it = wd[cc].get(qid)
            if it is None:
                wd[cc][qid] = dict(qid=qid, en=en, ar=clean_ar(ar, en) if (AR_OK.match(ar) and not AR_BAD.search(ar)) else '', lat=lat, lon=lon, pop=pop)
            else:
                it['pop'] = max(it['pop'], pop)
                if not it['ar'] and AR_OK.match(ar) and not AR_BAD.search(ar):
                    it['ar'] = clean_ar(ar, it['en'])
STATS['wikidata_items'] = sum(len(v) for v in wd.values())
STATS['wikidata_countries_fetched'] = len(wd)

# ---------- 1. fill empty Ar_Name on existing rows ----------
wgrid = Grid()
for cc, items in wd.items():
    for it in items.values():
        if it['ar']:
            wgrid.add(cc, it['lat'], it['lon'], it)
country_ar_names = {c['Ar_Name'] for c in orig_countries.values() if c['Ar_Name']}
ar_fill = {}      # locId -> arabic
ar_log = []
for c in orig_cities:
    if (c['Ar_Name'] or '').strip():
        continue
    nm = norm_core(c['city'])
    best = None
    for d, it in wgrid.near(c['country'], c['latitude'], c['longitude'], 3):
        s = sim(nm, norm_core(it['en']))
        if ((d <= 3 and s >= 0.9) or (d <= 0.3 and s >= 0.75)) and it['ar'] not in country_ar_names:
            k = s - 0.02 * d
            if best is None or k > best[0]:
                best = (k, it, d, s)
    if best:
        ar_fill[c['locId']] = best[1]['ar']
        ar_log.append((c['locId'], c['country'], c['city'], best[1]['ar'], best[1]['en'], best[1]['qid'], round(best[2], 2), round(best[3], 2)))
STATS['arabic_names_filled_on_existing_rows'] = len(ar_fill)

# ---------- 2. nearest-row time zone ----------
tz_grid = Grid()
for c in orig_cities:
    tz_grid.add(c['country'], c['latitude'], c['longitude'], c['time_zone'])
all_grid = defaultdict(list)       # coarse 1-degree cells, any country
for c in orig_cities:
    all_grid[(math.floor(c['latitude']), math.floor(c['longitude']))].append((c['latitude'], c['longitude'], c['time_zone']))
by_country_tz = defaultdict(list)
country_pts = defaultdict(list)
for c in orig_cities:
    country_pts[c['country']].append((c['latitude'], c['longitude'], c['time_zone']))
for c in orig_cities:
    by_country_tz[c['country']].append(c['time_zone'])

def pick_tz(cc, lat, lon):
    if by_country_tz.get(cc):
        for km in (25, 100, 400, 2000):
            near = tz_grid.near(cc, lat, lon, km)
            if near:
                return near[0][1], 'nearest-row'
        best = min(country_pts[cc], key=lambda p: hav(lat, lon, p[0], p[1]))
        return best[2], 'nearest-row'
    best = None
    for r in range(0, 16):
        for dx in range(-r, r + 1):
            for dy in range(-r, r + 1):
                if max(abs(dx), abs(dy)) != r:
                    continue
                for la, lo, tz in all_grid.get((math.floor(lat) + dx, math.floor(lon) + dy), ()):
                    d = hav(lat, lon, la, lo)
                    if best is None or d < best[0]:
                        best = (d, tz)
        if best and best[0] < r * 90:
            break
    return (best[1], 'nearest-any-country') if best else (0.0, 'default')

# ---------- 3. add missing cities ----------
cgrid = Grid()
names_by_country = defaultdict(set)
for c in orig_cities:
    cgrid.add(c['country'], c['latitude'], c['longitude'], c)
    names_by_country[c['country']].add(norm(c['city']))
next_id = max(c['locId'] for c in orig_cities) + 1
added, skipped = [], defaultdict(int)
skipped_names = []
for cc in sorted(wd):
    cand = [it for it in wd[cc].values() if it['pop'] >= MIN_POP]
    cand.sort(key=lambda it: -it['pop'])
    for it in cand:
        en = it['en']
        if not LATIN_OK.match(en) or len(en) > 60:
            skipped['non-latin/odd name'] += 1; continue
        if cgrid.near(cc, it['lat'], it['lon'], 2):
            skipped['already covered (existing row within 2 km)'] += 1; continue
        if norm(en) in names_by_country[cc]:
            skipped['same name exists elsewhere in country'] += 1
            skipped_names.append((cc, en, it['qid'])); continue
        tz, how = pick_tz(cc, it['lat'], it['lon'])
        row = dict(country=cc, city=en, latitude=round(it['lat'], 4), longitude=round(it['lon'], 4), time_zone=tz,
                   locId=next_id, Ar_Name=(it['ar'] if it['ar'] not in country_ar_names else None) or None, qid=it['qid'], pop=it['pop'], tzhow=how)
        next_id += 1
        added.append(row)
        cgrid.add(cc, row['latitude'], row['longitude'], row)
        names_by_country[cc].add(norm(en))
STATS['cities_added'] = len(added)
STATS['cities_added_with_arabic'] = sum(1 for r in added if r['Ar_Name'])
STATS['cities_skipped'] = dict(skipped)

# ---------- 4. countries ----------
cinfo = {}
with open(os.path.join(WD, 'countries.csv'), encoding='utf-8', newline='') as f:
    for r in csv.DictReader(f):
        cinfo.setdefault(r['code'], r)
MANUAL = {'AN': dict(en='Netherlands Antilles', ar='جزر الأنتيل الهولندية', iso3='ANT', num='530', cont='NA')}
# continent for new countries: take it from the nearest existing country (by city coordinates)
cont_of = {c['Code']: c['Continent_Code'] for c in orig_countries.values()}
all_codes_needed = {c['country'] for c in orig_cities} | {r['country'] for r in added}
cent = defaultdict(list)
for c in orig_cities + added:
    cent[c['country']].append((c['latitude'], c['longitude']))
def continent_for(code):
    la, lo = cent[code][0]
    best = None
    for cc, pts in cent.items():
        if cc in orig_countries and cc != code:
            for p in pts[:50]:
                d = hav(la, lo, p[0], p[1])
                if best is None or d < best[0]:
                    best = (d, cc)
    return cont_of.get(best[1]) if best else None
DLS = {'UA': 1, 'XK': 1}      # countries we add that observe DST; all others 0
new_countries = []
for code in sorted(all_codes_needed):
    if code in orig_countries:
        continue
    if code in MANUAL:
        m = MANUAL[code]; en, ar, iso3, num = m['en'], m['ar'], m['iso3'], m['num']
    elif code in cinfo:
        r = cinfo[code]; en, ar, iso3, num = r['en'], r['ar'], r['code3'], r['num']
    else:
        print('NO COUNTRY INFO FOR', code); continue
    new_countries.append(dict(Code=code, Continent_Code=continent_for(code), En_Name=en, iso3=iso3 or None,
                              Number=num or None, En_Full_Name=en, mazhab=None, way=None,
                              dls=DLS.get(code, 0), Ar_Name=ar or None, islamic=0))
STATS['countries_added'] = [(c['Code'], c['En_Name'], c['Ar_Name'], c['Continent_Code']) for c in new_countries]

# ---------- write ----------
db.execute("BEGIN")
db.executemany("UPDATE cityd SET Ar_Name=? WHERE locId=? AND (Ar_Name IS NULL OR trim(Ar_Name)='')",
               [(v, k) for k, v in ar_fill.items()])
db.executemany("INSERT INTO cityd(country,city,latitude,longitude,time_zone,locId,Ar_Name) VALUES (?,?,?,?,?,?,?)",
               [(r['country'], r['city'], r['latitude'], r['longitude'], r['time_zone'], r['locId'], r['Ar_Name']) for r in added])
for c in new_countries:
    db.execute("INSERT INTO Countries(Code,Continent_Code,En_Name,iso3,Number,En_Full_Name,mazhab,way,dls,Ar_Name,islamic) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
               tuple(c[k] for k in ('Code', 'Continent_Code', 'En_Name', 'iso3', 'Number', 'En_Full_Name', 'mazhab', 'way', 'dls', 'Ar_Name', 'islamic')))
db.commit()
db.execute("VACUUM")
STATS['after'] = dict(cities=db.execute("select count(*) from cityd").fetchone()[0],
                      countries=db.execute("select count(*) from Countries").fetchone()[0],
                      cities_with_arabic=db.execute("select count(*) from cityd where trim(coalesce(Ar_Name,''))<>''").fetchone()[0])

def w(name, header, rows):
    with open(os.path.join(REP, name), 'w', newline='', encoding='utf-8') as f:
        cw = csv.writer(f); cw.writerow(header); cw.writerows(rows)
w('added_cities.csv', ['country', 'city', 'ar', 'lat', 'lon', 'time_zone', 'tz_source', 'wikidata', 'population'],
  [(r['country'], r['city'], r['Ar_Name'] or '', r['latitude'], r['longitude'], r['time_zone'], r['tzhow'], r['qid'], int(r['pop'])) for r in added])
w('arabic_filled.csv', ['locId', 'country', 'city', 'ar_added', 'wikidata_label', 'wikidata', 'km', 'name_similarity'], ar_log)
w('skipped_name_collisions.csv', ['country', 'wikidata_label', 'wikidata'], skipped_names)
with open(os.path.join(REP, 'stats.json'), 'w', encoding='utf-8') as f:
    json.dump(STATS, f, indent=1, ensure_ascii=False)
print(json.dumps(STATS, indent=1, ensure_ascii=False))
