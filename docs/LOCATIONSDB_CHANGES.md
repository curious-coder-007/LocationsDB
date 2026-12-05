# LocationsDB: additive rebuild (Wikidata, CC0)

Date: 2026-12-05. Base: `locations.db` from LocationsDB release v1.0.0 (sha256 `3da6f929c3e2...d33d40f`, 8,515,584 bytes).
Result: `locations.db` (sha256 `7f8a770db000901fa99eed40ce04fc6ad9c236af93ada1d4e69d6a6ba5ab7526`, 9,183,232 bytes). This is the file after the Arabic-label cleaning pass described below.

## Rules followed
- Schema unchanged (`Countries`, `cityd`, same columns and types).
- Additive only. No row deleted. No city renamed. No coordinate or `time_zone` of an existing row changed. A city saved by (English name + country code) still resolves exactly as before.
- Only three kinds of change: new `Countries` rows, new `cityd` rows, and `Ar_Name` filled where it was empty.
- Duplicates are only listed (see below), not touched.

## Source and license
- **Wikidata**, queried through the public SPARQL endpoint (https://query.wikidata.org). Structured data in the main, Property, Lexeme and EntitySchema namespaces is **CC0**, so no attribution or share-alike is required (https://www.wikidata.org/wiki/Wikidata:Copyright, https://meta.wikimedia.org/wiki/License). A credit line is optional.
- The 202,513 original rows come from MuslimMateAndroid (GPL-3.0, per the LocationsDB README) and are kept as they were.
- GeoNames (CC BY 4.0) is **not used** in the final DB. Natural Earth (public domain) was only checked, not used (7,342 places worldwide, no Marsa Alam, no Arabic column in the simple file).

## time_zone is not used by the app (verified)
Checked on Azkar-App `dev` @ `eab5685` (`grep -rn "getTimezone()\|time_zone\|\.timezone" Azkar/src`):
- `City.getTimezone()` (City.java:175) has no caller anywhere in the source.
- The `time_zone` column is read only into the `City` object (City.java:61 and :80) and compared in `City.equals`.
- `LocationService.java:40` reads a different thing: the `time_zone` field of the ip2location web response.
- Prayer times use the latitude/longitude saved in preferences, not this column.
So the new rows' `time_zone` is a best-effort value: the `time_zone` of the nearest existing row in the same country (12,562 rows). For countries that had no rows (KP, XK, TL, SS, DJ, EH, CW, SX) it is the nearest row in any country (99 rows). Wikidata is not used for time zones.

## What was done (steps)
1. `fetch.py`, `run.py`, `heavy.py`, `countries.py` (folder `wikidata_fetch/`): one SPARQL query per country (ISO 3166-1 alpha-2 via property P297) for places whose type is city, town, village, human settlement, big city, capital, municipality or urban-type settlement (Q515, Q3957, Q532, Q486972, Q1549591, Q5119, Q15284, Q202216) with coordinates (P625) and an English label, with the Arabic label (if any) and population (P1082, max value). Rows are kept if they have an Arabic label or population >= 1,000. One more query lists countries with ISO codes and Arabic names.
2. `build_additive.py ORIG_DB WD_DIR OUT_DB REPORT_DIR` builds the new DB:
   - **Arabic fill**: for each existing row with an empty `Ar_Name`, take the Arabic label of a Wikidata place in the same country if it is within 3 km and the English names match closely (similarity >= 0.9 after dropping Al/El/Ad prefixes and accents), or within 0.3 km and similarity >= 0.75. Arabic labels must be Arabic letters only (labels with commas or a country suffix are dropped). An Arabic label that equals a country name is rejected (this stopped "Benin City" getting the Arabic name of the country Benin).
   - **New cities**: Wikidata places with population >= 1,000 that are not already covered: skipped if an existing row in the same country is within 2 km, or the same English name already exists in that country (it would be hidden by the app's `GROUP BY city`). Names must be plain Latin text.
   - **time_zone**: nearest existing row, see above. **Coordinates** are rounded to 4 decimals.
   - **New countries**: any country code used by `cityd` or by a new city without a `Countries` row. English name, ISO3, numeric code and Arabic name come from Wikidata. `Continent_Code` comes from the nearest existing country. `dls` is 1 for UA and XK and 0 for the rest. `mazhab` and `way` are NULL and `islamic` is 0 (the app never reads these three columns, only Code, En_Name, Ar_Name, dls).
3. `validate.py`, `app_queries_check.py`: checks, below.
4. `dup_report.py`: lists duplicates (no changes).

## Arabic label cleaning (`clean_ar` in build_additive.py)
Every Wikidata Arabic label passes through `clean_ar` before it is used (fill or new city):
- Remove Arabic diacritics and tatweel; convert Persian ي/ك to Arabic ي/ك.
- Strip a trailing "(...)" disambiguation suffix (e.g. "(الأرجنتين)").
- Strip a leading administrative prefix (محافظة، ولاية، إقليم، بلدية، مقاطعة) and a leading مدينة/قرية/بلدة, except when the English name itself contains City/Town (e.g. مدينة الشيخ زايد for Sheikh Zayed City).
- If anything suspicious remains (parentheses, Latin letters, digits, non-Arabic letters, or length < 2 or > 40), the Arabic name is left empty rather than keeping a bad label.
Result of this pass: 248 labels adjusted (73 on existing rows, 175 on added cities) and 9 labels left empty. A full audit of all 8,134 Arabic names after the rebuild flags none of the above problems.

## Numbers
| | before | after |
|---|---|---|
| Countries rows | 213 | 234 (+21) |
| City rows (`cityd`) | 202,513 | 215,174 (+12,661) |
| City rows with an Arabic name | 876 | 8,134 |
| File size | 8.5 MB | 9.2 MB |
| Cities listed in the app UI (after `GROUP BY city`) | 175,681 | 189,779 |

- New `Countries` rows (21): NG Nigeria, UA Ukraine, HN Honduras, PY Paraguay, UG Uganda, MM Myanmar (issue #104 and the same bug in five more countries), plus AN, AX, CW, DJ, EH, GG, KP, MO, MP, SS, SX, TC, TL, XK, YT. All have an Arabic name.
- New cities: 12,661, of which 3,389 have an Arabic name. Largest additions: IR 1,331, RO 1,159, NE 828, AR 616, TR 506, GR 481, PE 441, AZ 414, MD 414, GE 376.
- Arabic names filled on existing rows: 3,869.
- Skipped while adding: 8,111 already covered within 2 km, 1,442 same name elsewhere in the country (`skipped_name_collisions.csv`), 760 with a non-Latin or odd English label.
- Country examples (rows, with Arabic name), before to after: Nigeria 281 (0) to 344 (53); Ukraine 898 (0) to 909 (33); Egypt 134 (104) to 308 (279); Saudi Arabia 80 (71) to 188 (180); Morocco 173 (111) to 234 (175); Syria 30 (26) to 194 (191); Yemen 13 (10) to 120 (93); Iraq 55 (54) to 123 (122).

## The three issues
- **#93 Marsa Alam**: added, EG, 25.0667, 34.9, `Ar_Name` مرسى علم, time_zone 2.0 (Wikidata Q1001901).
- **#104 Nigeria**: `Countries` now has NG, with the Arabic name نيجيريا. `Country.getCountryFromCodeOrName("NG")` finds it, so the first-launch auto location (Benin City) can be changed to any of 344 Nigerian cities. The same fix covers UA, HN, PY, UG, MM.
- **#106**: Hafar Al-Batin added (SA, 28.4342, 45.9636, حفر الباطن, time_zone 3.0, Q27400). Saudi Arabia 80 to 188 rows. Coverage and Arabic names improved as above. Not done: cleaning duplicates and mojibake, a refresh mechanism.

## Validation (all pass; `validate.py` output)
- Same schema; `PRAGMA integrity_check` ok; `locId` unique.
- Every original city row still exists and `(country, city, latitude, longitude, time_zone)` of all 202,513 original rows is identical; `Ar_Name` changed only on rows where it was empty (3,874 rows). All 213 original `Countries` rows identical.
- Every `cityd.country` has a `Countries` row (before: 13 codes had none).
- New English names: Latin letters only (no mojibake). New and filled Arabic names: Arabic characters only. Coordinates in range. No new row repeats an existing (country, city).
- The exact SQL the app runs (`Country.getAll` in both languages, `City.getCitiesInCountry`, `City.getCityFromEngName`, `Country.getCountryFromCodeOrName`) was run against the new DB for every country and a sample of up to 15 cities per country: 0 lookup failures, NG/UA/HN/PY/UG/MM now found. NF (Norfolk Island) still has no city, as before.
- **Not done: running the real Azkar-App in Xvfb.** This sandbox has a JRE only (no JDK, Maven or JavaFX), and the run ended before I could set one up. The SQL check above uses SQLite directly (same engine as the app's sqlite-jdbc). Please do one run of the app with this file in `jarFiles/db/locations.db` (settings, then choose country Nigeria).

## Known gaps and caveats
- Five filled Arabic labels look like they name the wrong place (the Wikidata item matched is a different settlement): Ral, Layla, Al ddayer, Offa, Dhamar. Not decided yet, so they are left as filled. Blanking them is one SQL UPDATE each if you decide against them.
- Not fetched, so they got no Arabic fill and no additions: US, FR, DE, IT, GB, PL, AT, ES, CN, SE, AU, RU, NL, CA (already well covered, over 3,000 rows each). Indonesia returned only 6 places (Wikidata has few population values there). India, Japan and Ukraine were fetched with higher population limits (5,000, 5,000, 30,000) because of endpoint timeouts.
- Wikidata quality varies. A few Arabic labels may not be the usual Arabic spelling, and country assignment of disputed areas follows Wikidata. Please spot-check `arabic_filled.csv` and `added_cities.csv` (the Wikidata item id is in each row).
- The old rows keep their problems: English names with broken characters (e.g. "Kيssamos", "Azج§ Zج§ahran"), title-case oddities, and only 8,134 of 215,174 cities with an Arabic name.
- New cities near the edge of a country can have the time_zone of a neighbour row. Not used by the app.
- The app has no index on `cityd.country` or `city` (each lookup scans the table). Unchanged and not part of this work; an index would be a small, safe speed-up if wanted.
- Updating the file in the LocationsDB release does not reach users who already have a `locations.db` (the app only downloads when the file is missing). You chose to skip the version check for now.

## Duplicates (listed only, nothing removed)
- Same name in the same country within 25 km: 2,035 groups, 8,062 extra rows (`duplicates_same_name.csv`). The app shows one of them (`GROUP BY city`).
- Different spelling of the same place within 3 km (name similarity >= 0.88): 1,383 pairs (`duplicates_near_spelling.csv`). Saudi examples: Riyad / Riyadh, Ad Dammam / Dammam, Al Khobar / Khobar, Al Madina / Al Madinah, Khamis Mushait / Khamis Mushayt, Tabouk / Tabuk, Yamama / Yamamah, Al Qatif / Qatif.
- If you later want to merge them, keep the row that users are most likely to have saved, and keep the old name working by keeping both rows or by mapping in the app.

## Files in this delivery (this branch)
- `locations.db`: the new database (replaces the v1.0.0 file at the repo root).
- `scripts/build_additive.py`: the build script (includes `clean_ar`). Rebuild: `python3 scripts/build_additive.py orig_locations.db wikidata_input new_locations.db reports` (original = LocationsDB v1.0.0). Re-running the fetch later gives newer Wikidata data.
- `scripts/validate.py`, `scripts/app_queries_check.py`: the validation checks described above. `scripts/dup_report.py`: the duplicate listing. `scripts/audit_ar.py`: the Arabic-name audit (usage: `python3 scripts/audit_ar.py reports`).
- `wikidata_fetch/`: `fetch.py`, `run.py`, `heavy.py`, `countries.py` (the SPARQL fetch).
- `wikidata_input/`: the per-country query results used for this build, so it can be repeated exactly.
- `docs/LOCATIONSDB_CHANGES.md`: this document. `docs/size-analysis.md`: why the file is 9.2 MB and what does and does not shrink it (Egyptian Arabic).
- `reports/`: `stats.json`, `added_cities.csv`, `arabic_filled.csv`, `skipped_name_collisions.csv` from the final build, plus `duplicates_same_name.csv` and `duplicates_near_spelling.csv` (computed on English names and coordinates, unchanged by the cleaning pass).
- `tools/swap_tzdb.py`: not part of LocationsDB - the Azkar-App bundled-JRE timezone swap for issue #121, kept here so all current work is reviewable in one place.
