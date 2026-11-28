"""Build high-school -> UNC tables for the Charlotte region.

Inputs (hs_flows/raw/):
  unc_light.json      UNC System "Freshmen Admissions and Performance" dashboard (Applied, Admitted,
                      Enrolled tab). Rows [district, high_school, 'ALL'|'UNC Charlotte', err, json{year:{En,Ad,Ap}}].
                      'ALL' = freshmen at any of the 16 UNC universities.
  unc_freshmen_by_hs_part1.json  same, all 16 campuses, for the first 8 CMS schools (sample of full detail).
  unc_county_campus.json  UNC "Enrollment" dashboard, Where Students Come From: new first-time
                      freshmen by NC county of origin x campus x fall term. Rows [campus, county, year, n].
  ccd_directory_2023_metro7.csv  NCES CCD school directory 2023 (Urban Institute API), 7 counties.
  hs_location_overrides.csv  hand-entered locations for schools newer than the CCD file.
Outputs (hs_flows/clean/):
  dim_high_school.csv, fact_hs_unc_total.csv, fact_hs_unc_campus.csv, fact_county_unc_campus.csv,
  qa_hs_flow_totals.csv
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
COUNTY_FIPS = {"Mecklenburg": "37119", "Union": "37179", "Cabarrus": "37025", "Gaston": "37071",
               "Iredell": "37097", "Lincoln": "37109", "Rowan": "37159"}


def norm(s):
    s = s.lower().replace("&", "and")
    s = re.sub(r"\b(high school|high|school|hs|sch|the|academy|acad|secondary)\b", " ", s)
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def explode(rows):
    recs = []
    for d, hs, inst, err, js in rows:
        if err or hs == "__district__":
            continue
        for yr, v in json.loads(js).items():
            recs.append(dict(district=d, hs_name=hs, institution=inst, fall_year=int(yr),
                             applied=v.get("Ap", 0), admitted=v.get("Ad", 0), enrolled=v.get("En", 0)))
    return pd.DataFrame(recs)


def main():
    light = json.load(open(RAW / "unc_light.json"))
    full = json.load(open(RAW / "unc_freshmen_by_hs_part1.json"))
    nerr = sum(1 for r in light + full if r[3])
    if nerr:
        print(f"WARNING: {nerr} rows with errors dropped", file=sys.stderr)
    f = pd.concat([explode(light), explode(full)]).drop_duplicates(
        ["district", "hs_name", "institution", "fall_year"], keep="first")

    # --- dim_high_school: match UNC names to CCD within the same district, fuzzy on name
    ccd = pd.read_csv(RAW / "ccd_directory_2023_metro7.csv", dtype={"ncessch": str, "leaid": str})
    ccd = ccd[ccd.school_level.isin([3, 4]) | (ccd.charter == 1)]
    ov = pd.read_csv(RAW / "hs_location_overrides.csv") if (RAW / "hs_location_overrides.csv").exists() else pd.DataFrame()
    # out-of-region charters picked up by the district list (Stanly, Wilkes, Guilford)
    f = f[~f.district.isin(["Gray Stone Day School", "Thomas Academy", "Phoenix Academy Inc"])]
    hs = f[["district", "hs_name"]].drop_duplicates().reset_index(drop=True)
    out = []
    for _, r in hs.iterrows():
        rec = dict(district=r.district, hs_name=r.hs_name)
        o = ov[(ov.district == r.district) & (ov.hs_name == r.hs_name)] if len(ov) else ov
        if len(o):
            o = o.iloc[0]
            rec.update(ncessch=None, ccd_name=None, county=o.county, city=o.city, latitude=o.latitude,
                       longitude=o.longitude, charter=o.charter, enrollment_2023=None, match="manual")
            out.append(rec); continue
        pool = ccd[ccd.lea_name.str.lower().str[:12] == r.district.lower()[:12]]
        if pool.empty:
            pool = ccd
        names = {norm(n): i for i, n in pool.school_name.items()}
        m = difflib.get_close_matches(norm(r.hs_name), list(names), n=1, cutoff=0.6)
        if not m and len(pool) == 1:              # single-school charter LEA
            m = [next(iter(names))]
        if m:
            c = pool.loc[names[m[0]]]
            rec.update(ncessch=c.ncessch, ccd_name=c.school_name, county=c.county, city=c.city,
                       latitude=c.lat, longitude=c.lon, charter=int(c.charter),
                       enrollment_2023=c.enrollment, match="ccd")
        else:
            rec.update(match="unmatched")
        out.append(rec)
    dim = pd.DataFrame(out)
    dim.insert(0, "hs_id", range(1, len(dim) + 1))
    dim["county_fips"] = dim.county.map(COUNTY_FIPS)
    dim.to_csv(OUT / "dim_high_school.csv", index=False)

    fact = f.merge(dim[["hs_id", "district", "hs_name"]], on=["district", "hs_name"])
    cols = ["hs_id", "fall_year", "applied", "admitted", "enrolled"]
    tot = fact[fact.institution == "ALL"][cols]
    tot.sort_values(["hs_id", "fall_year"]).to_csv(OUT / "fact_hs_unc_total.csv", index=False)

    camp = fact[fact.institution != "ALL"].copy()
    camp["unitid"] = camp.institution.map(CAMPUS_UNITID)
    camp = camp[["hs_id", "unitid", "fall_year", "applied", "admitted", "enrolled"]]
    camp = camp[camp[["applied", "admitted", "enrolled"]].sum(axis=1) > 0]
    camp.sort_values(["hs_id", "unitid", "fall_year"]).to_csv(OUT / "fact_hs_unc_campus.csv", index=False)

    # county x campus
    cc_path = RAW / "unc_county_campus.json"
    if cc_path.exists():
        cc = pd.DataFrame(json.load(open(cc_path)), columns=["institution", "county", "fall_year", "new_freshmen"])
        cc["unitid"] = cc.institution.map(CAMPUS_UNITID)
        cc["county_fips"] = cc.county.map(COUNTY_FIPS)
        cc = cc[cc.county_fips.notna()]
        cc[["county_fips", "county", "unitid", "fall_year", "new_freshmen"]].sort_values(
            ["county_fips", "unitid", "fall_year"]).to_csv(OUT / "fact_county_unc_campus.csv", index=False)

    # QA: for schools with full detail, the 'ALL' total must equal the sum of campuses
    full_ids = camp.groupby("hs_id").unitid.nunique()
    full_ids = full_ids[full_ids > 1].index
    s = camp[camp.hs_id.isin(full_ids)].groupby(["hs_id", "fall_year"]).enrolled.sum()
    t = tot[tot.hs_id.isin(full_ids)].set_index(["hs_id", "fall_year"]).enrolled
    qa = pd.concat([t.rename("enrolled_all"), s.rename("enrolled_sum_campuses")], axis=1).fillna(0)
    qa["diff"] = qa.enrolled_all - qa.enrolled_sum_campuses
    qa.reset_index().to_csv(OUT / "qa_hs_flow_totals.csv", index=False)
    print(len(dim), "high schools;", (dim.match == "unmatched").sum(), "unmatched;",
          len(tot), "total rows;", len(camp), "campus rows; QA mismatches:", int((qa["diff"] != 0).sum()))
    if (dim.match == "unmatched").any():
        print(dim[dim.match == "unmatched"][["district", "hs_name"]].to_string())


if __name__ == "__main__":
    main()
