"""Replace lib/tzdb.dat inside install4j preCreated JRE bundles (.tar.gz).
Usage: python swap_tzdb.py tzdb.dat windows-amd64-1.8.0_271.tar.gz linux-amd64-1.8.0_221.tar.gz
Writes <name>-tz2026f.tar.gz next to each input. Originals are not modified.
Finds tzdb.dat at any depth (lib/tzdb.dat, jre/lib/tzdb.dat, jdk*/jre/lib/tzdb.dat).
Use a tzdb.dat from a JDK build for the same OS as each bundle."""
import sys, tarfile, io, copy, os
new = open(sys.argv[1], 'rb').read()
for p in sys.argv[2:]:
    out_path = p[:-len('.tar.gz')] + '-tz2026f.tar.gz'
    src = tarfile.open(p)
    out = tarfile.open(out_path, 'w:gz', format=src.format)
    hit = 0
    for m in src:
        name = m.name.lstrip('./')
        if m.isfile() and (name == 'lib/tzdb.dat' or name.endswith('/lib/tzdb.dat')):
            m2 = copy.copy(m); m2.size = len(new); out.addfile(m2, io.BytesIO(new)); hit += 1
            print('  replaced:', m.name)
        elif m.isfile():
            out.addfile(m, src.extractfile(m))
        else:
            out.addfile(m)
    out.close()
    print(out_path, 'replaced' if hit == 1 else 'WARNING: tzdb.dat found %d times' % hit)
