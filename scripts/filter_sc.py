"""Filter staged Scorecard CSVs to NC rows, then delete the staged copy.
usage: python -I filter_sc.py OUTDIR FILE...
MERGED*: keep STABBR == NC; adds UNITIDs to OUTDIR/nc_unitids.txt
FieldOfStudy*/Most-Recent-Cohorts-Field*: keep UNITID in nc_unitids.txt (plus IPEDS NC ids if present)
"""
import csv, sys, os
from pathlib import Path
csv.field_size_limit(10**9)
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
idf = out / "nc_unitids.txt"
ids = set(idf.read_text().split()) if idf.exists() else set()
for extra in [Path("/home/claude/out/clean/dim_institution.csv")]:
    if extra.exists():
        with open(extra) as f:
            ids |= {r["unitid"] for r in csv.DictReader(f)}
for fn in sys.argv[2:]:
    p = Path(fn); n = 0
    with open(p, newline="", encoding="utf-8-sig", errors="replace") as f, open(out / p.name, "w", newline="", encoding="utf-8") as g:
        r = csv.reader(f); w = csv.writer(g); h = next(r); w.writerow(h)
        hu = [c.upper() for c in h]
        if p.name.startswith("MERGED"):
            si, ui = hu.index("STABBR"), hu.index("UNITID")
            for row in r:
                if len(row) > si and row[si] == "NC":
                    w.writerow(row); ids.add(row[ui]); n += 1
        else:
            ui = hu.index("UNITID")
            for row in r:
                if row and row[ui] in ids:
                    w.writerow(row); n += 1
    print(p.name, n)
    os.remove(p)
idf.write_text("\n".join(sorted(ids)))
