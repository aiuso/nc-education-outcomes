"""Build high-school -> UNC campus flow tables for the Charlotte region.

Inputs (hs_flows/raw/):
  unc_freshmen_by_hs.json  rows [district, high_school, institution|'ALL', err, json{year:{En,Ad,Ap}}]
                           pulled from the UNC System "Freshmen Admissions and Performance"
                           dashboard (Applied, Admitted, Enrolled tab), one filter combo per row.
  ccd_directory_2023_metro7.csv  NCES CCD school directory 2023 (via Urban Institute API),
                           schools in Mecklenburg, Union, Cabarrus, Gaston, Iredell, Lincoln, Rowan.
Outputs (hs_flows/clean/):
  dim_high_school.csv, fact_hs_unc_flow.csv, qa_hs_flow_totals.csv
"""
import json, re, sys, difflib
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW, OUT = ROOT / "hs_flows" / "raw", ROOT / "hs_flows" / "clean"

CAMPUS_UNITID = {
    "Appalachian State University": 197869, "East Carolina University": 198464,
    "Elizabeth City State University": 198507, "Fayetteville State University": 198543,
    "NC Agricultural and Technical State University": 199102, "UNC Asheville": 199111,
    "UNC-Chapel Hill": 199120, "UNC Charlotte": 199139, "UNC Greensboro": 199148,
    "North Carolina Central University": 199157, "UNC School of the Arts": 199184,
    "NC State University": 199193, "UNC Wilmington": 199218, "UNC Pembroke": 199281,
    "Winston-Salem State University": 199999, "Western Carolina University": 200004,
}

def norm(s):
    s = s.lower().replace("&", "and")
    s = re.sub(r"\b(high school|high|school|hs|sch|the|academy|acad)\b", " ", s)
    return re.sub(r"[^a-z0-9]+", " ", s).strip()

def main():
    rows = json.load(open(RAW / "unc_freshmen_by_hs.json"))
    bad = [r for r in rows if r[3]]
    if bad:
        print(f"WARNING: {len(bad)} rows with errors dropped", file=sys.stderr)
    recs = []
    for d, hs, inst, err, js in rows:
        if err:
            continue
        for yr, v in json.loads(js).items():
            recs.append(dict(district=d, hs_name=hs, institution=inst, fall_year=int(yr),
                             applied=v.get("Ap", 0), admitted=v.get("Ad", 0), enrolled=v.get("En", 0)))
    f = pd.DataFrame(recs).drop_duplicates(["district", "hs_name", "institution", "fall_year"], keep="last")

    # --- dim_high_school: match UNC names to CCD by district (LEA) + fuzzy name
    ccd = pd.read_csv(RAW / "ccd_directory_2023_metro7.csv", dtype={"ncessch": str, "leaid": str})
    ccd = ccd[ccd.school_level.isin([3, 4]) | (ccd.charter == 1)]
    hs = f[["district", "hs_name"]].drop_duplicates().reset_index(drop=True)
    out = []
    for _, r in hs.iterrows():
        pool = ccd[ccd.lea_name.str.lower().str[:12] == r.district.lower()[:12]]
        if pool.empty:
            pool = ccd
        names = {norm(n): i for i, n in pool.school_name.items()}
        m = difflib.get_close_matches(norm(r.hs_name), list(names), n=1, cutoff=0.6)
        c = pool.loc[names[m[0]]] if m else None
        out.append(dict(district=r.district, hs_name=r.hs_name,
                        ncessch=c.ncessch if c is not None else None,
                        ccd_name=c.school_name if c is not None else None,
                        county=c.county if c is not None else None,
                        city=c.city if c is not None else None,
                        latitude=c.lat if c is not None else None,
                        longitude=c.lon if c is not None else None,
                        charter=int(c.charter) if c is not None else None,
                        enrollment_2023=c.enrollment if c is not None else None))
    dim = pd.DataFrame(out)
    dim.insert(0, "hs_id", range(1, len(dim) + 1))
    dim.to_csv(OUT / "dim_high_school.csv", index=False)

    fact = f.merge(dim[["hs_id", "district", "hs_name"]], on=["district", "hs_name"])
    camp = fact[fact.institution != "ALL"].copy()
    camp["unitid"] = camp.institution.map(CAMPUS_UNITID)
    camp = camp[["hs_id", "unitid", "fall_year", "applied", "admitted", "enrolled"]]
    camp = camp[(camp[["applied", "admitted", "enrolled"]].sum(axis=1) > 0)]
    camp.sort_values(["hs_id", "unitid", "fall_year"]).to_csv(OUT / "fact_hs_unc_flow.csv", index=False)

    # QA: dashboard "All UNC" total vs sum of campuses
    tot = fact[fact.institution == "ALL"].groupby(["hs_id", "fall_year"])[["enrolled"]].sum()
    s = camp.groupby(["hs_id", "fall_year"])[["enrolled"]].sum()
    qa = tot.join(s, lsuffix="_all", rsuffix="_sum_campuses", how="outer").fillna(0)
    qa["diff"] = qa.enrolled_all - qa.enrolled_sum_campuses
    qa.reset_index().to_csv(OUT / "qa_hs_flow_totals.csv", index=False)
    print(len(dim), "high schools;", dim.ncessch.isna().sum(), "unmatched to CCD;",
          len(camp), "flow rows; QA mismatches:", int((qa["diff"] != 0).sum()))

if __name__ == "__main__":
    main()
