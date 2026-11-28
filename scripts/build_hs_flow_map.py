"""Build a self-contained HTML flow map: Charlotte-region high schools -> UNC campuses.
Reads hs_flows/clean/{dim_high_school,fact_hs_unc_flow}.csv and clean/dim_institution.csv.
Writes hs_flows/hs_unc_flow_map.html
"""
import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
C = ROOT / "hs_flows" / "clean"
hs = pd.read_csv(C / "dim_high_school.csv")
inst = pd.read_csv(ROOT / "clean" / "dim_institution.csv", dtype={"unitid": int})
SHORT = {197869: "App State", 198464: "ECU", 198507: "ECSU", 198543: "Fayetteville St", 199102: "NC A&T",
         199111: "UNC Asheville", 199120: "UNC-Chapel Hill", 199139: "UNC Charlotte", 199148: "UNCG",
         199157: "NC Central", 199184: "UNCSA", 199193: "NC State", 199218: "UNCW", 199281: "UNC Pembroke",
         199999: "Winston-Salem St", 200004: "Western Carolina"}
camp = inst[inst.unitid.isin(SHORT)][["unitid", "latitude", "longitude"]].copy()
camp["name"] = camp.unitid.map(SHORT)

tot = pd.read_csv(C / "fact_hs_unc_total.csv")
uc = pd.read_csv(C / "fact_hs_unc_campus.csv"); uc = uc[uc.unitid == 199139]
cc = pd.read_csv(C / "fact_county_unc_campus.csv")
hs = hs.astype(object).where(hs.notna(), None)
data = {
    "hs": hs[["hs_id", "hs_name", "district", "county", "latitude", "longitude", "charter"]].to_dict("records"),
    "campus": camp.to_dict("records"),
    "tot": tot[["hs_id", "fall_year", "applied", "admitted", "enrolled"]].values.tolist(),
    "uncc": uc[["hs_id", "fall_year", "enrolled"]].values.tolist(),
    "cc": cc[["county", "unitid", "fall_year", "new_freshmen"]].values.tolist(),
}
tpl = (ROOT / "scripts" / "hs_flow_map_template.html").read_text()
out = ROOT / "hs_flows" / "hs_unc_flow_map.html"
geo = (ROOT / "hs_flows" / "raw" / "nc_counties_geo.json").read_text()
out.write_text(tpl.replace("/*DATA*/null", json.dumps(data, separators=(",", ":"))).replace("/*GEO*/null", geo))
print("wrote", out, len(data["hs"]), "schools")
