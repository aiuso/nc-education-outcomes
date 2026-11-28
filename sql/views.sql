-- views.sql: the analysis layer. load.sql runs this at the end; you can also rerun it alone:
--   psql -U postgres -f sql/views.sql
--
-- Formulas live here once so every query and chart uses the same math.
--   Real dollars   = nominal x dim_year.cpi_factor_2024 (CPI-U, July-June academic year).
--   Debt-to-earnings = median debt / median annual earnings. Above 0.8 = "at risk" (project rule).
--   Payback years  = debt / (10% of discretionary income), where discretionary income = earnings - $22,590
--                    (150% of the 2024 federal poverty guideline for one person), the income-driven-repayment rule.
--                    Interest is ignored (first pass). NULL when earnings are below $22,590.

-- 1. Sticker price in 2024 dollars --------------------------------------------------------------
CREATE OR REPLACE VIEW mart.v_price_real AS
SELECT p.unitid, i.name, i.sector, i.level, p.acad_year, y.shock,
       p.tuition_fees_instate                                   AS tuition_fees_instate_nominal,
       round(p.tuition_fees_instate  * y.cpi_factor_2024)       AS tuition_fees_instate_2024,
       round(p.tuition_fees_outstate * y.cpi_factor_2024)       AS tuition_fees_outstate_2024,
       round(p.room_board_on_campus  * y.cpi_factor_2024)       AS room_board_2024,
       round(p.cost_of_attendance_on_campus * y.cpi_factor_2024) AS cost_of_attendance_2024
FROM mart.fact_price p
JOIN mart.dim_institution i USING (unitid)
JOIN mart.dim_year y        USING (acad_year);

-- 2. Net price (after grants) by family income, 2024 dollars --------------------------------------
--    Two sources overlap (IPEDS 2008-2022, Scorecard 2009-2025); filter on source.
CREATE OR REPLACE VIEW mart.v_net_price_real AS
SELECT n.unitid, i.name, i.sector, n.acad_year, n.band_id, b.label AS family_income, n.source,
       n.avg_net_price                              AS net_price_nominal,
       round(n.avg_net_price * y.cpi_factor_2024)   AS net_price_2024
FROM mart.fact_net_price n
JOIN mart.dim_institution i USING (unitid)
JOIN mart.dim_income_band b USING (band_id)
JOIN mart.dim_year y        USING (acad_year)
WHERE n.avg_net_price IS NOT NULL;

-- 3. Program outcomes: one row per school x major x credential, latest Scorecard release -----------
--    Dollars are NOMINAL: everyone in this release is the same completion cohort, so comparisons
--    across schools and majors are fair without inflation adjustment.
CREATE OR REPLACE VIEW mart.v_field_latest AS
SELECT f.unitid, i.name AS school, i.sector, i.level, i.hbcu,
       f.cip4, d.title AS major, d.cip2, d.stem_flag_approx,
       f.credlev, c.cred_label AS credential,
       f.ipedscount1, f.ipedscount2,
       f.debt_all_stgp_eval_mdn                 AS debt_median,
       f.earn_mdn_1yr, f.earn_mdn_4yr, f.earn_mdn_5yr,
       f.earn_count_wne_4yr                     AS earners_4yr,
       round(f.earn_count_gt_hs_4yr / nullif(f.earn_count_wne_4yr, 0), 3) AS share_above_hs_grad_4yr,
       round(f.debt_all_stgp_eval_mdn / nullif(f.earn_mdn_4yr, 0), 3)     AS debt_to_earnings_4yr,
       CASE WHEN f.earn_mdn_4yr > 22590
            THEN round(f.debt_all_stgp_eval_mdn / (0.10 * (f.earn_mdn_4yr - 22590)), 1) END AS payback_years_4yr,
       (f.debt_all_stgp_eval_mdn / nullif(f.earn_mdn_4yr, 0)) > 0.8        AS at_risk,
       f.suppressed_cols,
       f.debt_all_stgp_eval_n                   AS borrowers_n
FROM mart.fact_field_outcomes f
JOIN mart.dim_institution i USING (unitid)
LEFT JOIN mart.dim_field d  USING (cip4)
LEFT JOIN mart.dim_credential c USING (credlev)
WHERE f.fos_file = 'Most-Recent-Cohorts-Field-of-Study.csv';

-- 4. School-level value: latest year with 10-year earnings, 2024 dollars --------------------------
--    Earnings are for federal aid recipients, measured about 10 years after entry.
CREATE OR REPLACE VIEW mart.v_school_value AS
WITH e AS (
    SELECT DISTINCT ON (unitid) unitid, sc_data_year, earn_median, share_above_hs_threshold
    FROM mart.fact_earnings_inst
    WHERE years_after_entry = 10 AND earn_median IS NOT NULL
    ORDER BY unitid, sc_data_year DESC
)
SELECT e.unitid, i.name, i.sector, i.level, i.hbcu, e.sc_data_year,
       round(a.debt_median_completers * y.cpi_factor_2024) AS debt_completers_2024,
       round(e.earn_median * y.cpi_factor_2024)            AS earnings_10yr_2024,
       e.share_above_hs_threshold                          AS share_above_hs_grad_10yr,
       round(a.debt_median_completers / nullif(e.earn_median, 0), 3) AS debt_to_earnings,
       CASE WHEN e.earn_median * y.cpi_factor_2024 > 22590
            THEN round(a.debt_median_completers * y.cpi_factor_2024
                       / (0.10 * (e.earn_median * y.cpi_factor_2024 - 22590)), 1) END AS payback_years,
       comp.gr150_4yr_bach, comp.gr150_2yr
FROM e
JOIN mart.dim_institution i USING (unitid)
JOIN mart.dim_year y ON y.acad_year = e.sc_data_year
LEFT JOIN mart.fact_aid_debt a ON a.unitid = e.unitid AND a.acad_year = e.sc_data_year
LEFT JOIN LATERAL (
    SELECT gr150_4yr_bach, gr150_2yr FROM mart.fact_completion c
    WHERE c.unitid = e.unitid AND (c.gr150_4yr_bach IS NOT NULL OR c.gr150_2yr IS NOT NULL)
    ORDER BY gr_file_year DESC LIMIT 1
) comp ON true;
