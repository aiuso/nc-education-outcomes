-- Trade and technical credentials vs bachelor's degrees (NC).
-- Run after load.sql, from the folder that holds clean/:  psql -d yourdb -f sql/trades.sql
--
-- Sources: College Scorecard field-of-study, most-recent release (mart.fact_field_outcomes)
--          BLS OEWS May 2025, North Carolina (mart.fact_occupation_wage_nc)
-- Grain of Scorecard data: school x 4-digit CIP x credential level. Scorecard cannot split a
-- 4-digit CIP (e.g. 51.09 pools radiography, sonography, respiratory therapy, surgical tech).
--
-- "Typical" values below are COUNT-WEIGHTED AVERAGES OF PROGRAM MEDIANS, not true medians:
-- Scorecard publishes only program-level medians. Programs whose value is privacy-suppressed
-- drop out, so every measure comes with a coverage share (completers in programs that published
-- the value / all completers).

DROP TABLE IF EXISTS mart.dim_trade_program CASCADE;
CREATE TABLE mart.dim_trade_program (
  trade_id text PRIMARY KEY,
  trade_label text,
  trade_group text,
  cip4 text,
  primary_credlev integer,
  soc_code text,
  cip4_shared_with text,
  cip4_note text
);
\copy mart.dim_trade_program FROM 'clean/dim_trade_program.csv' WITH (FORMAT csv, HEADER true, NULL '')

DROP TABLE IF EXISTS mart.fact_occupation_wage_nc CASCADE;
CREATE TABLE mart.fact_occupation_wage_nc (
  soc_code text,
  occ_title text,
  oews_year integer,
  area text,
  employment numeric,
  employment_rse_pct numeric,
  annual_mean_wage numeric,
  mean_wage_rse_pct numeric,
  annual_p10 numeric,
  annual_p25 numeric,
  annual_median numeric,
  annual_p75 numeric,
  annual_p90 numeric,
  top_coded boolean,
  PRIMARY KEY (soc_code, oews_year)
);
\copy mart.fact_occupation_wage_nc FROM 'clean/fact_occupation_wage_nc.csv' WITH (FORMAT csv, HEADER true, NULL '')

-- 1. Most-recent release, one row per program, with completers and suppression flags.
CREATE OR REPLACE VIEW mart.v_fos_latest AS
SELECT f.*,
       COALESCE(f.ipedscount1, 0) + COALESCE(f.ipedscount2, 0)            AS completers,
       'earn_mdn_1yr' = ANY (string_to_array(f.suppressed_cols, ';'))           AS earn1_suppressed,
       'earn_mdn_5yr' = ANY (string_to_array(f.suppressed_cols, ';'))           AS earn5_suppressed,
       'debt_all_stgp_eval_mdn' = ANY (string_to_array(f.suppressed_cols, ';')) AS debt_suppressed
FROM mart.fact_field_outcomes f
WHERE f.fos_file = 'Most-Recent-Cohorts-Field-of-Study.csv';

-- 2. Statewide roll-up by CIP4 x credential level.
CREATE OR REPLACE VIEW mart.v_fos_rollup_nc AS
SELECT cip4, credlev,
       COUNT(*) FILTER (WHERE completers > 0)                               AS programs,
       SUM(completers)                                                      AS completers,
       -- earnings 1 year after completion
       COUNT(earn_mdn_1yr)                                                  AS programs_earn1,
       COUNT(*) FILTER (WHERE earn1_suppressed)                             AS programs_earn1_suppressed,
       SUM(earn_count_wne_1yr) FILTER (WHERE earn_mdn_1yr IS NOT NULL)      AS earn1_n,
       ROUND(SUM(earn_mdn_1yr * earn_count_wne_1yr) / NULLIF(SUM(earn_count_wne_1yr) FILTER (WHERE earn_mdn_1yr IS NOT NULL), 0)) AS earn1_typical,
       ROUND(SUM(completers) FILTER (WHERE earn_mdn_1yr IS NOT NULL) / NULLIF(SUM(completers), 0), 3) AS earn1_coverage,
       -- earnings 5 years after completion
       COUNT(earn_mdn_5yr)                                                  AS programs_earn5,
       COUNT(*) FILTER (WHERE earn5_suppressed)                             AS programs_earn5_suppressed,
       SUM(earn_count_wne_5yr) FILTER (WHERE earn_mdn_5yr IS NOT NULL)      AS earn5_n,
       ROUND(SUM(earn_mdn_5yr * earn_count_wne_5yr) / NULLIF(SUM(earn_count_wne_5yr) FILTER (WHERE earn_mdn_5yr IS NOT NULL), 0)) AS earn5_typical,
       ROUND(SUM(completers) FILTER (WHERE earn_mdn_5yr IS NOT NULL) / NULLIF(SUM(completers), 0), 3) AS earn5_coverage,
       -- federal loan debt at completion, borrowers only
       COUNT(debt_all_stgp_eval_mdn)                                        AS programs_debt,
       COUNT(*) FILTER (WHERE debt_suppressed)                              AS programs_debt_suppressed,
       SUM(debt_all_stgp_eval_n) FILTER (WHERE debt_all_stgp_eval_mdn IS NOT NULL) AS debt_n,
       ROUND(SUM(debt_all_stgp_eval_mdn * debt_all_stgp_eval_n) / NULLIF(SUM(debt_all_stgp_eval_n) FILTER (WHERE debt_all_stgp_eval_mdn IS NOT NULL), 0)) AS debt_typical,
       ROUND(SUM(completers) FILTER (WHERE debt_all_stgp_eval_mdn IS NOT NULL) / NULLIF(SUM(completers), 0), 3) AS debt_coverage
FROM mart.v_fos_latest
GROUP BY cip4, credlev;

-- 3. Share of students borrowing at the schools that offer each CIP4 x credlev
--    (school-wide rate, completer-weighted; latest Scorecard year with data).
CREATE OR REPLACE VIEW mart.v_fos_borrow_share AS
WITH yr AS (SELECT MAX(acad_year) AS y FROM mart.fact_aid_debt WHERE share_borrowing IS NOT NULL)
SELECT f.cip4, f.credlev,
       ROUND(SUM(a.share_borrowing * f.completers) / NULLIF(SUM(f.completers) FILTER (WHERE a.share_borrowing IS NOT NULL), 0), 3) AS share_borrowing_at_schools
FROM mart.v_fos_latest f
JOIN mart.fact_aid_debt a ON a.unitid = f.unitid AND a.acad_year = (SELECT y FROM yr)
WHERE f.completers > 0
GROUP BY f.cip4, f.credlev;

-- 4. Benchmark: every bachelor's program in NC.
CREATE OR REPLACE VIEW mart.v_bachelor_benchmark_nc AS
SELECT 3 AS credlev,
       SUM(completers) AS completers,
       ROUND(SUM(earn_mdn_1yr * earn_count_wne_1yr) / NULLIF(SUM(earn_count_wne_1yr) FILTER (WHERE earn_mdn_1yr IS NOT NULL), 0)) AS earn1_typical,
       ROUND(SUM(earn_mdn_5yr * earn_count_wne_5yr) / NULLIF(SUM(earn_count_wne_5yr) FILTER (WHERE earn_mdn_5yr IS NOT NULL), 0)) AS earn5_typical,
       ROUND(SUM(debt_all_stgp_eval_mdn * debt_all_stgp_eval_n) / NULLIF(SUM(debt_all_stgp_eval_n) FILTER (WHERE debt_all_stgp_eval_mdn IS NOT NULL), 0)) AS debt_typical,
       ROUND(SUM(completers) FILTER (WHERE earn_mdn_5yr IS NOT NULL) / NULLIF(SUM(completers), 0), 3) AS earn5_coverage
FROM mart.v_fos_latest
WHERE credlev = 3;

-- 5. The comparison: one row per trade x credential level (certificate and associate),
--    with the same-CIP bachelor's, the all-bachelor's benchmark and the NC occupation wage.
CREATE OR REPLACE VIEW mart.v_trade_vs_bachelor AS
SELECT t.trade_id, t.trade_label, t.trade_group, t.cip4, fld.title AS cip4_title,
       r.credlev, c.cred_label, (r.credlev = t.primary_credlev) AS is_primary_credential,
       t.cip4_shared_with,
       r.programs, r.completers,
       r.earn1_typical, r.earn1_coverage, r.earn5_typical, r.earn5_coverage, r.earn5_n, r.programs_earn5,
       r.debt_typical, r.debt_coverage, r.debt_n, r.programs_debt,
       b.share_borrowing_at_schools,
       ROUND(r.debt_typical / NULLIF(r.earn1_typical, 0), 2)  AS debt_to_earn1,
       ROUND(r.debt_typical / NULLIF(r.earn5_typical, 0), 2)  AS debt_to_earn5,
       CASE WHEN r.programs_earn5 = 0 AND r.programs_earn1 = 0 THEN 'no published earnings'
            WHEN r.programs_earn5 < 3 OR COALESCE(r.earn5_coverage, 0) < 0.25 THEN 'thin'
            ELSE 'ok' END                                     AS earnings_quality,
       CASE WHEN r.programs_debt = 0 THEN 'no published debt'
            WHEN r.programs_debt < 3 THEN 'thin'
            ELSE 'ok' END                                     AS debt_quality,
       -- same field, bachelor's level (e.g. BSN for nursing); NULL when no NC bachelor's in that CIP4
       bs.completers    AS same_cip_ba_completers,
       bs.earn5_typical AS same_cip_ba_earn5,
       bs.debt_typical  AS same_cip_ba_debt,
       ROUND(bs.debt_typical / NULLIF(bs.earn5_typical, 0), 2) AS same_cip_ba_debt_to_earn5,
       -- all NC bachelor's
       ba.earn1_typical AS all_ba_earn1,
       ba.earn5_typical AS all_ba_earn5,
       ba.debt_typical  AS all_ba_debt,
       ROUND(ba.debt_typical / NULLIF(ba.earn5_typical, 0), 2) AS all_ba_debt_to_earn5,
       -- occupation wages, all NC workers in the occupation (any experience, any training route)
       w.soc_code, w.occ_title, w.oews_year, w.employment AS occ_employment_nc,
       w.annual_p25 AS occ_wage_p25, w.annual_median AS occ_wage_median, w.annual_p75 AS occ_wage_p75,
       ROUND(r.debt_typical / NULLIF(w.annual_median, 0), 2) AS debt_to_occ_median
FROM mart.dim_trade_program t
JOIN mart.v_fos_rollup_nc r        ON r.cip4 = t.cip4 AND r.credlev IN (1, 2)
LEFT JOIN mart.dim_field fld       ON fld.cip4 = t.cip4
LEFT JOIN mart.dim_credential c    ON c.credlev = r.credlev
LEFT JOIN mart.v_fos_borrow_share b ON b.cip4 = t.cip4 AND b.credlev = r.credlev
LEFT JOIN mart.v_fos_rollup_nc bs  ON bs.cip4 = t.cip4 AND bs.credlev = 3
CROSS JOIN mart.v_bachelor_benchmark_nc ba
LEFT JOIN mart.fact_occupation_wage_nc w ON w.soc_code = t.soc_code AND w.oews_year = 2025
WHERE r.programs > 0;

-- Tableau export (one row per trade, its main credential only):
-- \copy (SELECT * FROM mart.v_trade_vs_bachelor WHERE is_primary_credential ORDER BY trade_group, trade_id) TO 'clean/agg_trade_vs_bachelor.csv' WITH (FORMAT csv, HEADER true)
