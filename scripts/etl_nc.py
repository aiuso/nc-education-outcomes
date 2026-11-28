"""NC college cost, debt and earnings ETL.

Usage:
  python -I etl_nc.py --landing DIR --out DIR

landing/ layout expected (any missing source is skipped and logged):
  scorecard/College_Scorecard_Raw_Data_*.zip
  fos/Most-Recent-Cohorts-Field-of-Study_*.zip
  ipeds/*.zip            (HDyyyy, ICyyyy_AY, SFAyyzz, GRyyyy, GR200_yy, EFyyyyA, Cyyyy_A)
  fred/NCUR.csv, fred/CPIAUCSL.csv
  fsa/*.xls*             (Portfolio by Location)
  nyfed/*.xlsx

Output: out/raw_nc/<source>/*.csv (NC rows, original columns, all text),
        out/clean/*.csv (star schema), out/load_log.csv
Money stays nominal; Scorecard PrivacySuppressed/NULL -> empty + suppressed flag.
"""
import argparse, csv, datetime as dt, hashlib, io, re, sys, zipfile
from pathlib import Path
import pandas as pd

SUPP = {"PrivacySuppressed", "NULL", "", "NA", "."}
LOG = []
NOTES = []


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def log(source, path, note=""):
    p = Path(path)
    LOG.append(dict(source=source, file_name=p.name, sha256=sha256(p), bytes=p.stat().st_size,
                    file_mtime_utc=dt.datetime.fromtimestamp(p.stat().st_mtime, dt.timezone.utc).isoformat(), note=note))


def read_csv_bytes(b):
    for enc in ("utf-8-sig", "latin-1"):
        try:
            return pd.read_csv(io.BytesIO(b), dtype=str, keep_default_na=False, encoding=enc, low_memory=False)
        except UnicodeDecodeError:
            continue


def num(s):
    s = s.astype(str).str.strip()
    return pd.to_numeric(s.where(~s.isin(SUPP)), errors="coerce")


def supp(s):
    return s.astype(str).str.strip().eq("PrivacySuppressed")


def upper_cols(df):
    df.columns = [c.strip().upper() for c in df.columns]
    return df


# ---------------------------------------------------------------- Scorecard
SC_MEASURES = {
    "aid_debt": {"PCTPELL": "pell_share", "PCTFLOAN": "share_borrowing", "DEBT_MDN": "debt_median_all",
                 "GRAD_DEBT_MDN": "debt_median_completers", "WDRAW_DEBT_MDN": "debt_median_noncompleters",
                 "DEBT_N": "debt_count"},
    "repayment": {"CDR2": "cdr2", "CDR3": "cdr3", "RPY_1YR_RT": "rpy_1yr_rt", "RPY_3YR_RT": "rpy_3yr_rt",
                  "RPY_5YR_RT": "rpy_5yr_rt", "RPY_7YR_RT": "rpy_7yr_rt"},
}


def scorecard(scdir, out):
    """scdir holds MERGEDyyyy_yy_PP.csv files already filtered to NC (or full files; filtered again here)."""
    frames = []
    for p in sorted(Path(scdir).glob("MERGED*_PP.csv")):
        m = re.search(r"MERGED(\d{4})_(\d{2})_PP\.csv$", p.name)
        log("scorecard", p, "NC-filtered copy of file in College_Scorecard_Raw_Data_11022026.zip")
        df = upper_cols(pd.read_csv(p, dtype=str, keep_default_na=False, low_memory=False))
        df = df[df["STABBR"].str.strip() == "NC"].copy()
        df.insert(0, "SC_DATA_YEAR", int(m.group(1)))
        frames.append(df)
    if not frames:
        NOTES.append("No Scorecard MERGED files found"); return None
    sc = pd.concat(frames, ignore_index=True)
    d = out / "raw_nc/scorecard"; d.mkdir(parents=True, exist_ok=True)
    sc["unitid"] = sc["UNITID"].astype(int)
    sc["acad_year"] = sc["SC_DATA_YEAR"]
    base = sc[["unitid", "acad_year"]]

    def wide(spec):
        t = base.copy()
        flags = []
        for c, new in spec.items():
            if c in sc:
                t[new] = num(sc[c])
                flags.append(supp(sc[c]).map({True: new, False: ""}))
            else:
                t[new] = pd.NA
        t["suppressed_cols"] = pd.concat(flags, axis=1).apply(lambda r: ";".join(x for x in r if x), axis=1) if flags else ""
        return t

    for k, spec in SC_MEASURES.items():
        wide(spec).to_csv(out / f"clean/fact_{k}.csv", index=False)

    # net price long
    rows = []
    for b in range(1, 6):
        for ctl in ("PUB", "PRIV"):
            c = f"NPT4{b}_{ctl}"
            if c in sc:
                t = base.copy(); t["band_id"] = b; t["control_group"] = ctl.lower()
                t["avg_net_price"] = num(sc[c]); t["is_suppressed"] = supp(sc[c])
                rows.append(t[t["avg_net_price"].notna() | t["is_suppressed"]])
    npf = pd.concat(rows); npf["source"] = "scorecard"

    # earnings long
    er = []
    for p in (6, 7, 8, 9, 10, 11):
        cols = {f"MD_EARN_WNE_P{p}": "earn_median", f"MN_EARN_WNE_P{p}": "earn_mean",
                f"GT_THRESHOLD_P{p}": "share_above_hs_threshold", f"COUNT_WNE_P{p}": "earn_count"}
        if f"MD_EARN_WNE_P{p}" not in sc and f"MN_EARN_WNE_P{p}" not in sc:
            continue
        t = base.copy(); t["years_after_entry"] = p
        anysupp = False
        for c, new in cols.items():
            t[new] = num(sc[c]) if c in sc else pd.NA
            anysupp = (supp(sc[c]) if c in sc else False) | anysupp
        t["is_suppressed"] = anysupp
        # Scorecard timing: earnings measured in data year's file refer to entry cohort
        # roughly (data_year - years_after_entry - 1); flagged approximate.
        t["entry_cohort_approx"] = t["acad_year"] - p - 1
        er.append(t[t[["earn_median", "earn_mean"]].notna().any(axis=1) | t["is_suppressed"]])
    pd.concat(er).rename(columns={"acad_year": "sc_data_year"}).to_csv(out / "clean/fact_earnings_inst.csv", index=False)

    comp = base.copy()
    for c, new in {"C150_4": "sc_c150_4yr", "C150_L4": "sc_c150_lt4yr", "C200_4": "sc_c200_4yr", "C200_L4": "sc_c200_lt4yr"}.items():
        comp[new] = num(sc[c]) if c in sc else pd.NA
    return sc, npf, comp


FOS_KEEP = ["IPEDSCOUNT1", "IPEDSCOUNT2", "DEBT_ALL_STGP_EVAL_N", "DEBT_ALL_STGP_EVAL_MDN", "DEBT_ALL_STGP_EVAL_MEAN",
            "DEBT_ALL_PP_EVAL_N", "DEBT_ALL_PP_EVAL_MDN", "DEBT_ALL_STGP_EVAL_MDN10YRPAY",
            "EARN_COUNT_WNE_HI_1YR", "EARN_MDN_HI_1YR", "EARN_COUNT_WNE_HI_2YR", "EARN_MDN_HI_2YR",
            "EARN_COUNT_WNE_1YR", "EARN_MDN_1YR", "EARN_GT_THRESHOLD_1YR",
            "EARN_COUNT_WNE_4YR", "EARN_MDN_4YR", "EARN_GT_THRESHOLD_4YR",
            "EARN_COUNT_WNE_5YR", "EARN_MDN_5YR", "EARN_GT_THRESHOLD_5YR",
            "EARN_COUNT_WNE_7YR", "EARN_MDN_7YR", "EARN_IN_STATE_1YR", "EARN_IN_STATE_5YR"]


def field_of_study(scdir, out, nc_ids):
    ids = {str(i) for i in nc_ids}
    parts = []
    for p in sorted(Path(scdir).glob("*.csv")):
        m = re.match(r"FieldOfStudyData(\d{2})(\d{2})_(\d{2})(\d{2})_PP\.csv$", p.name)
        if m:
            rel = f"20{m.group(1)}-{m.group(2)} & 20{m.group(3)}-{m.group(4)} completers"
            first = 2000 + int(m.group(1))
        elif p.name.startswith("Most-Recent-Cohorts-Field"):
            rel, first = "most_recent", None
        else:
            continue
        log("scorecard_fos", p, "NC-filtered copy")
        df = upper_cols(pd.read_csv(p, dtype=str, keep_default_na=False, low_memory=False))
        df = df[df["UNITID"].str.strip().isin(ids)].copy()
        df.insert(0, "FOS_FILE", p.name); df.insert(1, "POOLED_COMPLETION_COHORTS", rel); df.insert(2, "FIRST_COHORT_YEAR", first)
        parts.append(df)
    if not parts:
        NOTES.append("No field-of-study files found"); return
    df = pd.concat(parts, ignore_index=True)
    t = pd.DataFrame({"unitid": df["UNITID"].str.strip().astype(int),
                      "cip4": df["CIPCODE"].str.strip().str.zfill(4),
                      "credlev": pd.to_numeric(df["CREDLEV"], errors="coerce").astype("Int64"),
                      "fos_file": df["FOS_FILE"], "pooled_completion_cohorts": df["POOLED_COMPLETION_COHORTS"],
                      "first_cohort_year": df["FIRST_COHORT_YEAR"]})
    sup = []
    for c in FOS_KEEP:
        if c in df:
            col = df[c].fillna("")
            t[c.lower()] = num(col); sup.append(supp(col).map({True: c.lower(), False: ""}))
        else:
            t[c.lower()] = pd.NA
    t["suppressed_cols"] = pd.concat(sup, axis=1).apply(lambda r: ";".join(x for x in r if x), axis=1)
    # EARN_GT_THRESHOLD_nYR in field-of-study files is a COUNT of graduates above the HS-grad threshold, not a share
    t = t.rename(columns={c: c.replace("earn_gt_threshold_", "earn_count_gt_hs_") for c in t.columns if c.startswith("earn_gt_threshold_")})
    t["suppressed_cols"] = t["suppressed_cols"].str.replace("earn_gt_threshold_", "earn_count_gt_hs_")
    t.to_csv(out / "clean/fact_field_outcomes.csv", index=False)
    dims = pd.DataFrame({"cip4": t["cip4"], "title": df["CIPDESC"].str.strip().str.rstrip(".")}).drop_duplicates("cip4").sort_values("cip4")
    dims["cip2"] = dims["cip4"].str[:2]
    stem2 = {"01", "03", "11", "14", "15", "26", "27", "40", "41"}
    dims["stem_flag_approx"] = dims["cip2"].isin(stem2)
    dims.to_csv(out / "clean/dim_field.csv", index=False)
    pd.DataFrame({"credlev": t["credlev"], "cred_label": df["CREDDESC"].str.strip()}).drop_duplicates("credlev").sort_values("credlev").to_csv(out / "clean/dim_credential.csv", index=False)


# ---------------------------------------------------------------- IPEDS
def ipeds_read(zpath):
    with zipfile.ZipFile(zpath) as z:
        csvs = [n for n in z.namelist() if n.lower().endswith(".csv")]
        rv = [n for n in csvs if "_rv" in n.lower()]
        return upper_cols(read_csv_bytes(z.read((rv or csvs)[0])))


def ipeds_kind(name):
    n = Path(name).stem.upper()
    for pat, kind in [(r"^HD(\d{4})$", "HD"), (r"^IC(\d{4})_AY$", "IC_AY"), (r"^SFA(\d{2})(\d{2})(_P\d)?$", "SFA"),
                      (r"^GR200_(\d{2})$", "GR200"), (r"^GR(\d{4})$", "GR"), (r"^EF(\d{4})A$", "EFA"),
                      (r"^C(\d{4})_A$", "C_A")]:
        m = re.match(pat, n)
        if m:
            g = m.groups()
            if kind == "SFA": yr = 2000 + int(g[0]) if int(g[0]) < 80 else 1900 + int(g[0])
            elif kind == "GR200": yr = 2000 + int(g[0])
            else: yr = int(g[0])
            return kind, yr
    return None, None


def ipeds(ipdir, out):
    files = {}
    for z in sorted(ipdir.glob("*.zip")):
        k, y = ipeds_kind(z.name)
        if k: files.setdefault(k, {})[y] = z
    if "HD" not in files:
        NOTES.append("IPEDS HD files missing; IPEDS skipped"); return None
    hd = []
    for y, z in files["HD"].items():
        df = ipeds_read(z); log("ipeds", z)
        df = df[df["STABBR"].str.strip() == "NC"].copy(); df.insert(0, "FILE_YEAR", y); hd.append(df)
    hd = pd.concat(hd, ignore_index=True)
    nc_ids = set(pd.to_numeric(hd["UNITID"].str.strip(), errors="coerce").dropna().astype(int))
    raw = out / "raw_nc/ipeds"; raw.mkdir(parents=True, exist_ok=True)
    hd.to_csv(raw / "HD_nc.csv", index=False)
    other = {}
    for k, ys in files.items():
        if k == "HD": continue
        parts = []
        for y, z in sorted(ys.items()):
            df = ipeds_read(z); log("ipeds", z)
            u = pd.to_numeric(df["UNITID"].str.strip(), errors="coerce"); df = df[u.isin(nc_ids)].copy(); df.insert(0, "FILE_YEAR", y); parts.append(df)
        other[k] = pd.concat(parts, ignore_index=True)
        other[k].to_csv(raw / f"{k}_nc.csv", index=False)
    return hd, other


def sector(r):
    ctl = str(r.get("CONTROL", "")).strip(); lvl = str(r.get("ICLEVEL", "")).strip()
    sysn = str(r.get("F1SYSNAM", "")).upper(); sec = str(r.get("SECTOR", "")).strip()
    if sec == "0": return "administrative unit"
    if ctl == "1":
        if "UNIVERSITY OF NORTH CAROLINA" in sysn: return "UNC System"
        if lvl == "2" or "COMMUNITY COLLEGE" in sysn: return "NCCCS"
        return "public other"
    if sec == "99": return "not reported"
    return {"2": "private nonprofit", "3": "for-profit"}.get(ctl, "not reported")


def build_dim_institution(hd, out):
    hd = hd.copy()
    hd["uid"] = pd.to_numeric(hd["UNITID"].str.strip(), errors="coerce")
    hd = hd.dropna(subset=["uid"]).sort_values(["uid", "FILE_YEAR"])
    yrs = hd.groupby("uid")["FILE_YEAR"].agg(["min", "max"])
    # prefer the latest year in which the school reported a control type (sector 99 rows carry -3 everywhere)
    rep = hd[~hd["CONTROL"].astype(str).str.strip().isin(["-3", ""])]
    last_rep = rep.drop_duplicates("uid", keep="last").set_index("uid")
    last_any = hd.drop_duplicates("uid", keep="last").set_index("uid")
    last = pd.concat([last_rep, last_any[~last_any.index.isin(last_rep.index)]]).loc[yrs.index]
    def g(c): return last[c].astype(str).str.strip() if c in last else pd.Series("", index=last.index)
    car = g("C21BASIC") if "C21BASIC" in last else g("C18BASIC")
    dim = pd.DataFrame({
        "unitid": last.index.astype(int),
        "opeid6": g("OPEID").str.zfill(8).str[:6],
        "name": g("INSTNM"), "city": g("CITY"), "county": g("COUNTYNM"),
        "sector": last.apply(sector, axis=1),
        "level": g("ICLEVEL").map({"1": "4-year", "2": "2-year", "3": "less-than-2-year"}),
        "degree_granting": g("DEGGRANT").map({"1": True, "2": False}),
        "carnegie_basic_2021": car,
        "hbcu": g("HBCU").map({"1": True, "2": False}),
        "system_name": g("F1SYSNAM").replace({"-2": "", "-1": ""}),
        "latitude": g("LATITUDE"), "longitude": g("LONGITUD"),
        "first_year": yrs["min"], "last_year": yrs["max"]}, index=last.index).reset_index(drop=True)
    dim.to_csv(out / "clean/dim_institution.csv", index=False)
    dg = hd["DEGGRANT"].astype(str).str.strip().eq("1") if "DEGGRANT" in hd else True
    counts = hd.assign(dg=dg).groupby("FILE_YEAR").agg(all_nc=("uid", "size"), degree_granting=("dg", "sum"))
    return dim, counts


def ipeds_facts(other, out):
    res = {}
    if "IC_AY" in other:
        ic = other["IC_AY"]
        cols = {"TUITION2": "tuition_instate", "FEE2": "fees_instate", "TUITION3": "tuition_outstate", "FEE3": "fees_outstate",
                "CHG2AY3": "tuition_fees_instate", "CHG3AY3": "tuition_fees_outstate", "CHG4AY3": "books_supplies",
                "CHG5AY3": "room_board_on_campus", "CHG6AY3": "other_exp_on_campus"}
        t = pd.DataFrame({"unitid": ic["UNITID"].astype(int), "acad_year": ic["FILE_YEAR"]})
        for c, n in cols.items():
            t[n] = num(ic[c]) if c in ic else pd.NA
        t["cost_of_attendance_on_campus"] = t[["tuition_fees_instate", "books_supplies", "room_board_on_campus", "other_exp_on_campus"]].sum(axis=1, min_count=4)
        t.to_csv(out / "clean/fact_price.csv", index=False)
    if "SFA" in other:
        s = other["SFA"]; rows = []
        for b in range(1, 6):
            for pref, grp in (("NPT4", "public"), ("NPT4", "private")):
                pass
        # IPEDS net price by income: NPIS41..45 (public, in-state) and NPT41..45 (private)
        for b in range(1, 6):
            for c, grp in ((f"NPIS4{b}2", "pub"), (f"NPT4{b}2", "priv"), (f"NPIS4{b}", "pub"), (f"NPT4{b}", "priv")):
                if c in s:
                    t = pd.DataFrame({"unitid": s["UNITID"].astype(int), "acad_year": s["FILE_YEAR"], "band_id": b,
                                      "control_group": grp, "avg_net_price": num(s[c]), "is_suppressed": False})
                    rows.append(t[t["avg_net_price"].notna()])
        if rows:
            t = pd.concat(rows).drop_duplicates(["unitid", "acad_year", "band_id", "control_group"]); t["source"] = "ipeds_sfa"
            res["np"] = t
        aid = {"UAGRNTP": "share_any_grant", "UAGRNTA": "avg_grant_amt", "UPGRNTP": "share_pell_ipeds",
               "UFLOANP": "share_fed_loan_ipeds", "UFLOANA": "avg_fed_loan_ipeds", "NPGRN2": "avg_net_price_all_grant"}
        t = pd.DataFrame({"unitid": s["UNITID"].astype(int), "acad_year": s["FILE_YEAR"]})
        for c, n in aid.items():
            t[n] = num(s[c]) if c in s else pd.NA
        t.to_csv(out / "clean/fact_aid_ipeds.csv", index=False)
    comp = []
    if "GR" in other:
        g = other["GR"]
        # Bachelor's-seeking cohort (GRTYPE 2 = adjusted cohort, 3 = completers in 150%, 16 = transfer-out) for 4-yr;
        # 2-yr: 29 cohort, 30 completers 150%, 33 transfer-out.
        g = g.assign(GRTYPE=g["GRTYPE"].str.strip(), TOT=num(g.get("GRTOTLT", g.get("GRRACE24", pd.Series(dtype=str)))))
        g = g[g.get("CHRTSTAT", pd.Series("", index=g.index)).astype(str).str.strip().isin(["", "12", "13", "16", "2", "3", "4"]) | True]
        p = g.pivot_table(index=["UNITID", "FILE_YEAR"], columns="GRTYPE", values="TOT", aggfunc="sum")
        t = pd.DataFrame(index=p.index)
        def rate(a, b): return (p[a] / p[b]) if a in p and b in p else pd.NA
        t["gr150_4yr_bach"] = rate("3", "2"); t["transfer_out_4yr"] = rate("16", "2")
        t["gr150_2yr"] = rate("30", "29"); t["transfer_out_2yr"] = rate("33", "29")
        t = t.reset_index().rename(columns={"UNITID": "unitid", "FILE_YEAR": "gr_file_year"})
        t["unitid"] = t["unitid"].astype(int)
        t["entry_cohort_4yr"] = (t["gr_file_year"] - 6).astype("Int64"); t["entry_cohort_2yr"] = (t["gr_file_year"] - 3).astype("Int64")
        comp.append(t)
    if "GR200" in other:
        g = other["GR200"]
        t = pd.DataFrame({"unitid": g["UNITID"].astype(int), "gr_file_year": g["FILE_YEAR"],
                          "gr200_4yr_bach": num(g["BAGR200"]) / 100 if "BAGR200" in g else pd.NA,
                          "gr200_2yr": num(g["L4GR200"]) / 100 if "L4GR200" in g else pd.NA})
        comp.append(t)
    if comp:
        c = comp[0]
        for x in comp[1:]:
            c = c.merge(x, on=["unitid", "gr_file_year"], how="outer")
        res["comp"] = c
    if "EFA" in other:
        e = other["EFA"]
        line = e.get("EFALEVEL", e.get("LINE", pd.Series("", index=e.index))).astype(str).str.strip()
        tot = num(e.get("EFTOTLT", e.get("EFRACE24", pd.Series(dtype=str))))
        t = pd.DataFrame({"unitid": e["UNITID"].astype(int), "acad_year": e["FILE_YEAR"], "line": line, "total": tot})
        t = t[t["line"].isin(["1", "2", "29"])].pivot_table(index=["unitid", "acad_year"], columns="line", values="total", aggfunc="sum")
        t = t.rename(columns={"1": "fall_enrollment_total", "2": "fall_enrollment_undergrad", "29": "fall_enrollment_alt"}).reset_index()
        t.to_csv(out / "clean/fact_enrollment.csv", index=False)
    if "C_A" in other:
        c = other["C_A"]
        t = pd.DataFrame({"unitid": c["UNITID"].astype(int), "acad_year": c["FILE_YEAR"],
                          "cip6": c["CIPCODE"].str.strip(), "majornum": c.get("MAJORNUM", pd.Series("1", index=c.index)).str.strip(),
                          "awlevel": c["AWLEVEL"].str.strip(), "completions": num(c.get("CTOTALT", c.get("CRACE24", pd.Series(dtype=str))))})
        t = t[(t["cip6"] != "99") & (t["majornum"] == "1")]
        t["cip4"] = t["cip6"].str.replace(".", "", regex=False).str[:4]
        t.groupby(["unitid", "acad_year", "cip4", "awlevel"], as_index=False)["completions"].sum().to_csv(out / "clean/fact_completions_cip.csv", index=False)
    return res


# ---------------------------------------------------------------- FRED
def fred(fdir, out):
    def rd(sid):
        p = fdir / f"{sid}.csv"
        if not p.exists(): NOTES.append(f"FRED {sid} missing"); return None
        log("fred", p)
        df = pd.read_csv(p); df.columns = ["date", "value"]
        df["date"] = pd.to_datetime(df["date"]); df["value"] = pd.to_numeric(df["value"], errors="coerce")
        df["acad_year"] = df["date"].dt.year - (df["date"].dt.month < 7).astype(int)
        return df
    ur, cpi = rd("NCUR"), rd("CPIAUCSL")
    d = out / "raw_nc/fred"; d.mkdir(parents=True, exist_ok=True)
    years = pd.DataFrame({"acad_year": range(1980, dt.date.today().year + 1)})
    if ur is not None:
        ur.to_csv(d / "NCUR.csv", index=False)
        a = ur.groupby("acad_year").agg(nc_unemp_rate=("value", "mean"), n_months=("value", "count")).reset_index()
        a.loc[a["n_months"] < 12, "nc_unemp_rate"] = pd.NA
        years = years.merge(a[["acad_year", "nc_unemp_rate"]], how="left")
        ur[["date", "value"]].rename(columns={"value": "nc_unemp_rate"}).to_csv(out / "clean/fact_nc_unemployment_monthly.csv", index=False)
    if cpi is not None:
        cpi.to_csv(d / "CPIAUCSL.csv", index=False)
        a = cpi.groupby("acad_year").agg(cpi_u_avg=("value", "mean"), n=("value", "count")).reset_index()
        a.loc[a["n"] < 12, "cpi_u_avg"] = pd.NA
        base = cpi[cpi["date"].dt.year == 2024]["value"].mean()
        a["cpi_factor_2024"] = base / a["cpi_u_avg"]
        years = years.merge(a[["acad_year", "cpi_u_avg", "cpi_factor_2024"]], how="left")
    years["shock"] = years["acad_year"].map({2001: "dotcom", 2008: "great_recession", 2009: "great_recession", 2020: "covid"}).fillna("none")
    years.to_csv(out / "clean/dim_year.csv", index=False)


# ---------------------------------------------------------------- static dims
def static_dims(out):
    pd.DataFrame({"band_id": [1, 2, 3, 4, 5],
                  "label": ["$0-30,000", "$30,001-48,000", "$48,001-75,000", "$75,001-110,000", "$110,001+"]}).to_csv(out / "clean/dim_income_band.csv", index=False)
    p = out / "clean/dim_credential.csv"
    if not p.exists():
        pd.DataFrame({"credlev": [1, 2, 3, 4, 5, 6, 7, 8],
                      "cred_label": ["Undergraduate certificate or diploma", "Associate's degree", "Bachelor's degree",
                                     "Post-baccalaureate certificate", "Master's degree", "Doctoral degree",
                                     "First professional degree", "Graduate/professional certificate"]}).to_csv(p, index=False)


INT_COLS = {"unitid", "acad_year", "sc_data_year", "gr_file_year", "band_id", "credlev", "years_after_entry",
            "first_year", "last_year", "entry_cohort_4yr", "entry_cohort_2yr", "entry_cohort_approx", "first_cohort_year"}


def tidy(out):
    """Make CSVs COPY-safe: integer keys without .0, numeric lat/long, booleans as True/False."""
    for p in sorted((out / "clean").glob("*.csv")):
        df = pd.read_csv(p, dtype=str, keep_default_na=False)
        for c in df.columns:
            v = df[c].replace({"NA": "", "<NA>": "", "nan": "", "NaN": ""})
            if c in INT_COLS:
                v = pd.to_numeric(v, errors="coerce").round().astype("Int64").astype(str).replace({"<NA>": ""})
            elif c in ("latitude", "longitude"):
                v = pd.to_numeric(v, errors="coerce").astype(str).replace({"nan": ""})
            df[c] = v
        df.to_csv(p, index=False)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--landing", required=True); ap.add_argument("--out", required=True)
    a = ap.parse_args(); L, O = Path(a.landing), Path(a.out)
    (O / "clean").mkdir(parents=True, exist_ok=True)
    nc_ids = set()
    np_parts, comp_sc = [], None
    if (L / "scorecard").exists():
        r = scorecard(L / "scorecard", O)
        if r: sc, npf, comp_sc = r; np_parts.append(npf); nc_ids |= set(sc["unitid"])
    else: NOTES.append("Scorecard folder not found")
    ip = ipeds(L / "ipeds", O) if (L / "ipeds").exists() else None
    if ip:
        hd, other = ip; dim, counts = build_dim_institution(hd, O); counts.to_csv(O / "clean/qa_nc_institution_counts.csv")
        nc_ids |= set(dim["unitid"]); res = ipeds_facts(other, O)
        if "np" in res: np_parts.append(res["np"])
        comp = res.get("comp")
    else:
        NOTES.append("IPEDS files not found"); comp = None
    # backfill dim_institution with Scorecard-only schools (mostly closed before IPEDS HD 2002)
    dimp = O / "clean/dim_institution.csv"
    if 'sc' in dir() and dimp.exists():
        dim = pd.read_csv(dimp, dtype=str)
        miss = sc[~sc["unitid"].astype(str).isin(set(dim["unitid"]))].sort_values("SC_DATA_YEAR")
        if len(miss):
            yrs = miss.groupby("unitid")["SC_DATA_YEAR"].agg(["min", "max"])
            lastsc = miss.drop_duplicates("unitid", keep="last").set_index("unitid").loc[yrs.index]
            g = lambda c: lastsc[c].astype(str).str.strip().replace({"NULL": ""}) if c in lastsc else ""
            ctl = g("CONTROL"); lvl = g("PREDDEG")
            add = pd.DataFrame({"unitid": yrs.index.astype(str), "opeid6": g("OPEID6"), "name": g("INSTNM"), "city": g("CITY"),
                                "county": "", "sector": ctl.map({"1": "public other", "2": "private nonprofit", "3": "for-profit"}).fillna("unknown"),
                                "level": "", "degree_granting": "", "carnegie_basic_2021": "", "hbcu": g("HBCU").map({"1": "True", "0": "False"}),
                                "system_name": "", "latitude": g("LATITUDE"), "longitude": g("LONGITUDE"),
                                "first_year": yrs["min"].astype(str), "last_year": yrs["max"].astype(str)})
            add["source"] = "scorecard_only"
            dim["source"] = "ipeds_hd"
            pd.concat([dim, add], ignore_index=True).to_csv(dimp, index=False)
            NOTES.append(f"dim_institution: {len(add)} Scorecard-only schools added (not in IPEDS HD 2002-2024); sector from Scorecard CONTROL, NCCCS/UNC not split")
    if comp_sc is not None:
        comp_sc = comp_sc.rename(columns={"acad_year": "sc_data_year"})
        comp_sc.to_csv(O / "clean/fact_completion_scorecard.csv", index=False)
    if comp is not None: comp.to_csv(O / "clean/fact_completion.csv", index=False)
    if np_parts: pd.concat(np_parts).to_csv(O / "clean/fact_net_price.csv", index=False)
    if (L / "scorecard").exists() and nc_ids: field_of_study(L / "scorecard", O, nc_ids)
    if (L / "fred").exists(): fred(L / "fred", O)
    else: NOTES.append("FRED files not found")
    static_dims(O)
    tidy(O)
    pd.DataFrame(LOG).to_csv(O / "load_log.csv", index=False)
    (O / "etl_notes.txt").write_text("\n".join(NOTES))
    print("\n".join(NOTES) or "ok")


if __name__ == "__main__":
    main()
