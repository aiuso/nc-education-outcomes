-- Load NC degree warehouse CSVs into Postgres.
-- Run from the folder that holds clean/:  psql -U postgres -f sql/load.sql
-- Only the 15 core tables are dropped and rebuilt. Other mart tables (trades, high-school flows) are left alone,
-- but views built on these tables are dropped by CASCADE: rerun sql/trades.sql afterwards if you use it.
CREATE SCHEMA IF NOT EXISTS mart;

DROP TABLE IF EXISTS mart.dim_credential CASCADE;
CREATE TABLE mart.dim_credential (
  credlev integer,
  cred_label text
);
\copy mart.dim_credential FROM 'clean/dim_credential.csv' WITH (FORMAT csv, HEADER true, NULL '')

DROP TABLE IF EXISTS mart.dim_field CASCADE;
CREATE TABLE mart.dim_field (
  cip4 text,
  title text,
  cip2 text,
  stem_flag_approx boolean
);
\copy mart.dim_field FROM 'clean/dim_field.csv' WITH (FORMAT csv, HEADER true, NULL '')

DROP TABLE IF EXISTS mart.dim_income_band CASCADE;
CREATE TABLE mart.dim_income_band (
  band_id integer,
  label text
);
\copy mart.dim_income_band FROM 'clean/dim_income_band.csv' WITH (FORMAT csv, HEADER true, NULL '')

DROP TABLE IF EXISTS mart.dim_institution CASCADE;
CREATE TABLE mart.dim_institution (
  unitid integer,
  opeid6 text,
  name text,
  city text,
  county text,
  sector text,
  level text,
  degree_granting boolean,
  carnegie_basic_2021 text,
  hbcu boolean,
  system_name text,
  latitude numeric,
  longitude numeric,
  first_year integer,
  last_year integer,
  source text
);
\copy mart.dim_institution FROM 'clean/dim_institution.csv' WITH (FORMAT csv, HEADER true, NULL '')

DROP TABLE IF EXISTS mart.dim_year CASCADE;
CREATE TABLE mart.dim_year (
  acad_year integer,
  nc_unemp_rate numeric,
  cpi_u_avg numeric,
  cpi_factor_2024 numeric,
  shock text
);
\copy mart.dim_year FROM 'clean/dim_year.csv' WITH (FORMAT csv, HEADER true, NULL '')

DROP TABLE IF EXISTS mart.fact_aid_debt CASCADE;
CREATE TABLE mart.fact_aid_debt (
  unitid integer,
  acad_year integer,
  pell_share numeric,
  share_borrowing numeric,
  debt_median_all numeric,
  debt_median_completers numeric,
  debt_median_noncompleters numeric,
  debt_count numeric,
  suppressed_cols text
);
\copy mart.fact_aid_debt FROM 'clean/fact_aid_debt.csv' WITH (FORMAT csv, HEADER true, NULL '')

DROP TABLE IF EXISTS mart.fact_aid_ipeds CASCADE;
CREATE TABLE mart.fact_aid_ipeds (
  unitid integer,
  acad_year integer,
  share_any_grant numeric,
  avg_grant_amt numeric,
  share_pell_ipeds numeric,
  share_fed_loan_ipeds numeric,
  avg_fed_loan_ipeds numeric,
  avg_net_price_all_grant numeric
);
\copy mart.fact_aid_ipeds FROM 'clean/fact_aid_ipeds.csv' WITH (FORMAT csv, HEADER true, NULL '')

DROP TABLE IF EXISTS mart.fact_completion CASCADE;
CREATE TABLE mart.fact_completion (
  unitid integer,
  gr_file_year integer,
  gr150_4yr_bach numeric,
  transfer_out_4yr numeric,
  gr150_2yr numeric,
  transfer_out_2yr numeric,
  entry_cohort_4yr integer,
  entry_cohort_2yr integer,
  gr200_4yr_bach numeric,
  gr200_2yr numeric
);
\copy mart.fact_completion FROM 'clean/fact_completion.csv' WITH (FORMAT csv, HEADER true, NULL '')

DROP TABLE IF EXISTS mart.fact_completion_scorecard CASCADE;
CREATE TABLE mart.fact_completion_scorecard (
  unitid integer,
  sc_data_year integer,
  sc_c150_4yr numeric,
  sc_c150_lt4yr numeric,
  sc_c200_4yr numeric,
  sc_c200_lt4yr numeric
);
\copy mart.fact_completion_scorecard FROM 'clean/fact_completion_scorecard.csv' WITH (FORMAT csv, HEADER true, NULL '')

DROP TABLE IF EXISTS mart.fact_earnings_inst CASCADE;
CREATE TABLE mart.fact_earnings_inst (
  unitid integer,
  sc_data_year integer,
  years_after_entry integer,
  earn_median numeric,
  earn_mean numeric,
  share_above_hs_threshold numeric,
  earn_count numeric,
  is_suppressed boolean,
  entry_cohort_approx integer
);
\copy mart.fact_earnings_inst FROM 'clean/fact_earnings_inst.csv' WITH (FORMAT csv, HEADER true, NULL '')

DROP TABLE IF EXISTS mart.fact_field_outcomes CASCADE;
CREATE TABLE mart.fact_field_outcomes (
  unitid integer,
  cip4 text,
  credlev integer,
  fos_file text,
  pooled_completion_cohorts text,
  first_cohort_year integer,
  ipedscount1 numeric,
  ipedscount2 numeric,
  debt_all_stgp_eval_n numeric,
  debt_all_stgp_eval_mdn numeric,
  debt_all_stgp_eval_mean numeric,
  debt_all_pp_eval_n numeric,
  debt_all_pp_eval_mdn numeric,
  debt_all_stgp_eval_mdn10yrpay numeric,
  earn_count_wne_hi_1yr numeric,
  earn_mdn_hi_1yr numeric,
  earn_count_wne_hi_2yr numeric,
  earn_mdn_hi_2yr numeric,
  earn_count_wne_1yr numeric,
  earn_mdn_1yr numeric,
  earn_count_gt_hs_1yr numeric,
  earn_count_wne_4yr numeric,
  earn_mdn_4yr numeric,
  earn_count_gt_hs_4yr numeric,
  earn_count_wne_5yr numeric,
  earn_mdn_5yr numeric,
  earn_count_gt_hs_5yr numeric,
  earn_count_wne_7yr numeric,
  earn_mdn_7yr numeric,
  earn_in_state_1yr numeric,
  earn_in_state_5yr numeric,
  suppressed_cols text
);
\copy mart.fact_field_outcomes FROM 'clean/fact_field_outcomes.csv' WITH (FORMAT csv, HEADER true, NULL '')

DROP TABLE IF EXISTS mart.fact_nc_unemployment_monthly CASCADE;
CREATE TABLE mart.fact_nc_unemployment_monthly (
  date date,
  nc_unemp_rate numeric
);
\copy mart.fact_nc_unemployment_monthly FROM 'clean/fact_nc_unemployment_monthly.csv' WITH (FORMAT csv, HEADER true, NULL '')

DROP TABLE IF EXISTS mart.fact_net_price CASCADE;
CREATE TABLE mart.fact_net_price (
  unitid integer,
  acad_year integer,
  band_id integer,
  control_group text,
  avg_net_price numeric,
  is_suppressed boolean,
  source text
);
\copy mart.fact_net_price FROM 'clean/fact_net_price.csv' WITH (FORMAT csv, HEADER true, NULL '')

DROP TABLE IF EXISTS mart.fact_price CASCADE;
CREATE TABLE mart.fact_price (
  unitid integer,
  acad_year integer,
  tuition_instate numeric,
  fees_instate numeric,
  tuition_outstate numeric,
  fees_outstate numeric,
  tuition_fees_instate numeric,
  tuition_fees_outstate numeric,
  books_supplies numeric,
  room_board_on_campus numeric,
  other_exp_on_campus numeric,
  cost_of_attendance_on_campus numeric
);
\copy mart.fact_price FROM 'clean/fact_price.csv' WITH (FORMAT csv, HEADER true, NULL '')

DROP TABLE IF EXISTS mart.fact_repayment CASCADE;
CREATE TABLE mart.fact_repayment (
  unitid integer,
  acad_year integer,
  cdr2 numeric,
  cdr3 numeric,
  rpy_1yr_rt numeric,
  rpy_3yr_rt numeric,
  rpy_5yr_rt numeric,
  rpy_7yr_rt numeric,
  suppressed_cols text
);
\copy mart.fact_repayment FROM 'clean/fact_repayment.csv' WITH (FORMAT csv, HEADER true, NULL '')

ALTER TABLE mart.dim_institution ADD PRIMARY KEY (unitid);
ALTER TABLE mart.dim_year ADD PRIMARY KEY (acad_year);
ALTER TABLE mart.dim_income_band ADD PRIMARY KEY (band_id);
ALTER TABLE mart.dim_field ADD PRIMARY KEY (cip4);
ALTER TABLE mart.dim_credential ADD PRIMARY KEY (credlev);

-- analysis views
\ir views.sql
