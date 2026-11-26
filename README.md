# NC degree warehouse: data files

Data for "Is an NC degree still worth it? Cost, debt and earnings across three economic shocks".
Built Nov 25 to 26, 2026. Every file here covers North Carolina institutions only. The join key is the IPEDS `unitid`.

## Folder layout

| Path | What it holds |
|---|---|
| `clean/` | Star-schema CSVs, ready for `COPY` into Postgres (the tables are listed below) |
| `sql/trades.sql` | Run after `load.sql`. Loads `dim_trade_program` and `fact_occupation_wage_nc`, then builds the trade-vs-bachelor views (`mart.v_trade_vs_bachelor` and helpers). |
| `sql/load.sql` | Creates `mart.*` tables with types and primary keys, then runs `\copy` on every CSV. Tested on Postgres 16: every table loaded without errors. |
| `raw_nc/ipeds/` | IPEDS HD, IC_AY, SFA, GR and GR200 rows for NC, all original columns, plus a `FILE_YEAR` column |
| `raw_nc/scorecard/` | Scorecard `MERGED*_PP.csv` (30 years) and field-of-study files (10), NC rows only, original columns. `data.yaml` is Scorecard's own data dictionary. |
| `raw_nc/bls_oews/` | NC rows of the BLS OEWS May 2025 state file for the 36 occupations used here |
| `raw_nc/fred/` | NCUR and CPIAUCSL as downloaded |
| `scripts/etl_nc.py` | Rebuilds `clean/` from the landing files (`python -I etl_nc.py --landing DIR --out DIR`). The landing folder holds `ipeds/*.zip`, `fred/*.csv` and `scorecard/*.csv`. |
| `scripts/filter_sc.py` | Cuts the full Scorecard CSVs down to NC rows. The full files total about 4 GB; the NC rows are about 120 MB. |
| `load_log.csv` | SHA-256 hash, size and timestamp for every input file |

Conventions: money is **nominal** dollars. Convert to real 2024 dollars in views with `dim_year.cpi_factor_2024`. Empty cells are NULL. Scorecard privacy-suppressed cells (`PrivacySuppressed`, or `PS` in newer files) are NULL and listed in `suppressed_cols` (or flagged with `is_suppressed`). Fix, Nov 26: the ETL only recognised `PrivacySuppressed`, but every Scorecard file here writes `PS`, so the flags were empty. Values were already NULL and are unchanged. `fact_field_outcomes` has been rebuilt with correct flags; `fact_aid_debt`, `fact_repayment`, `fact_net_price`, `fact_earnings_inst` and `fact_completion_scorecard` still need a full ETL rerun to get theirs. They are never zero. Shares and rates are 0 to 1, except where a column note says otherwise.

## Sources

| Source | File(s) | Years obtained |
|---|---|---|
| College Scorecard, all data files | `College_Scorecard_Raw_Data_11022026.zip` from https://collegescorecard.ed.gov/data/ | MERGED 1996-97 to 2025-26; field of study 2014-15/2015-16 pooled to 2022-23/2023-24 pooled, plus most recent |
| IPEDS complete data files | https://nces.ed.gov/ipeds/datacenter/data/ (HD, ICyyyy_AY, SFAyyzz, GRyyyy, GR200_yy) | HD 2002-2024, IC_AY 2000-2023, SFA 2001-02 to 2022-23, GR 2000-2023, GR200 2008-2023 |
| BLS OEWS, May 2025 state file | `oesm25st.zip` from https://www.bls.gov/oes/special-requests/oesm25st.zip (fetched through the built-in browser; bls.gov blocks the cloud workspace) | May 2025 only |
| FRED NCUR | https://fred.stlouisfed.org/series/NCUR | Jan 1976 to Oct 2026 |
| FRED CPIAUCSL | https://fred.stlouisfed.org/series/CPIAUCSL | used for July-to-June academic years through 2024-25 |

## Tables

### Dimensions

**dim_institution** (289 rows; key `unitid`). 243 schools come from IPEDS HD 2002-2024 (`source = ipeds_hd`), taking attributes from their latest year. Another 46 appear only in Scorecard 1996-2001 (`source = scorecard_only`); most are small schools that closed before 2002.
`opeid6`, `name`, `city`, `county`, `sector` (UNC System, NCCCS, private nonprofit, for-profit, public other, administrative unit), `level` (4-year, 2-year, less-than-2-year), `degree_granting`, `carnegie_basic_2021` (IPEDS C21BASIC code), `hbcu`, `system_name`, `latitude`, `longitude`, `first_year` and `last_year` (first and last file year in which the school appears).
Sector rule: public schools whose IPEDS system name is "University of North Carolina" are UNC System. Other public 2-year schools are NCCCS. The UNC System Office is tagged `administrative unit`.
Check: 2024 has 138 degree-granting NC schools (16 UNC, 58 NCCCS, 50 private nonprofit, 12 for-profit, plus the System Office and 1 other public). Per-year counts are in `qa_nc_institution_counts.csv`.

**dim_year** (1980-2026; key `acad_year`; 2008 means 2008-09). `nc_unemp_rate` is the July-to-June mean of NCUR; `cpi_u_avg` is the July-to-June mean of CPI-U. `cpi_factor_2024` is the calendar-2024 CPI average divided by `cpi_u_avg`, so multiply nominal dollars by it to get 2024 dollars. `shock` is dotcom (2001), great_recession (2008, 2009), covid (2020) or none. A year is left NULL until all 12 months exist.

**dim_income_band** (`band_id` 1 to 5: $0-30k, $30-48k, $48-75k, $75-110k, $110k+). **dim_credential** (`credlev` 1 to 8, Scorecard labels). **dim_trade_program** (28 rows; key `trade_id`). Hand-built map from trade programs (electrician, HVAC, welding, LPN, radiography, dental hygiene and so on) to a Scorecard 4-digit CIP, the credential level the program usually is (`primary_credlev`), and a BLS SOC occupation code. `cip4_shared_with` lists trades that sit in the same 4-digit CIP, so their Scorecard numbers are identical. **dim_field** (337 CIP 4-digit codes in the NC field-of-study files). It has `title`, `cip2`, and `stem_flag_approx`, which is based only on the CIP 2-digit family. Swap in the DHS STEM list if you need a precise flag.

### Facts

| Table | Grain | Measures | Source | Coverage |
|---|---|---|---|---|
| fact_price | unitid × acad_year | tuition and fees in-state and out-of-state, books, on-campus room and board, other expenses, `cost_of_attendance_on_campus` (the sum, only when all 4 parts exist) | IPEDS IC_AY | 2000-2023, 2,754 rows. Room and board is mostly missing for community colleges, which have no dorms. |
| fact_net_price | unitid × acad_year × band_id × source | `avg_net_price`; `control_group` pub/priv; `source` ipeds_sfa or scorecard | IPEDS SFA (NPIS4x2, NPT4x2); Scorecard NPT4x_PUB/PRIV | IPEDS 2008-2022, Scorecard 2009-2025, 20,582 rows. The two sources overlap, so filter on `source`. A few values are negative (grants larger than cost); they are real. |
| fact_aid_ipeds | unitid × acad_year | share with any grant, average grant, Pell share, federal loan share and average (IPEDS reports shares as 0-100) | IPEDS SFA | 2001-2022 |
| fact_aid_debt | unitid × acad_year | `pell_share`, `share_borrowing`, median debt (all, completers, non-completers), `debt_count` | Scorecard | debt 1997-2024; Pell share 2008-2025; share borrowing 2009-2025 |
| fact_repayment | unitid × acad_year | `cdr2` (1996-2012), `cdr3` (2011-2024), repayment rates at 1/3/5/7 years (2009-2016 only) | Scorecard | 5,256 rows |
| fact_completion | unitid × gr_file_year | 150% rates for the bachelor's cohort (4-year) and full 2-year cohort, transfer-out rates, 200% rates, `entry_cohort_4yr` = file year - 6, `entry_cohort_2yr` = file year - 3 | IPEDS GR, GR200 | 2000-2023 files, roughly 1994-2020 entry cohorts |
| fact_completion_scorecard | unitid × sc_data_year | C150_4, C150_L4, C200_4, C200_L4 | Scorecard | cross-check for the IPEDS rates |
| fact_earnings_inst | unitid × sc_data_year × years_after_entry (6 to 11) | median, mean, share earning above a high-school graduate, count | Scorecard | 2003-2022 data years; median at 6 years has 1,583 rows, at 10 years 1,276 |
| fact_field_outcomes | unitid × cip4 × credlev × fos_file | completers (IPEDSCOUNT1/2), median and mean Stafford/Grad PLUS debt, Parent PLUS debt, 10-year payment, and median earnings at 1, 2, 4, 5 and 7 years with counts | Scorecard field of study | 10 releases, 70,722 rows. Each release pools 2 completion cohorts (`pooled_completion_cohorts`, `first_cohort_year`). |
| fact_occupation_wage_nc | soc_code × oews_year | NC employment, annual mean and 10th/25th/median/75th/90th percentile wages, relative standard errors | BLS OEWS | May 2025, 36 occupations (the trades below plus all occupations) |
| agg_trade_vs_bachelor | trade × credlev | Export of `mart.v_trade_vs_bachelor` for Tableau (see Trades section) | derived | 53 rows; filter `is_primary_credential` for one row per trade |
| fact_nc_unemployment_monthly | month | NC unemployment rate, seasonally adjusted | FRED NCUR | 1976-01 to 2026-10 |

## Coverage gaps and caveats

1. **Federal Student Aid NC loan portfolio and NY Fed 2025 snapshots are not included yet.** Those files weren't downloaded in this pass, so `fact_state_debt` from the plan doesn't exist yet. Links are in `download_list.txt`, groups 4 and 5.
2. **IPEDS HD 2000 and 2001, IC_AY 2024, and SFA 2000-01 and 2023-24 are missing.** Those files were unavailable, or released under different names, when this was built. Schools active only in 2000-2001 come from Scorecard instead.
3. **Net price starts in 2008-09.** For the dotcom era, use sticker price (`fact_price`) and grant averages (`fact_aid_ipeds`), and label those series as different measures.
4. **Scorecard earnings and debt cover only federal aid recipients.** Small cells are suppressed. `entry_cohort_approx` in `fact_earnings_inst` is a rough estimate (data year - years after entry - 1). Before publishing cohort claims, check it against the timing table in Scorecard's documentation (`data.yaml` and the Scorecard data documentation).
5. **Field-of-study outcomes start with 2014-15 completers.** Older releases report earnings as `earn_mdn_hi_1yr` and `_2yr`. Newer ones use `earn_mdn_1yr`, `_4yr`, `_5yr` and `_7yr`, so match measures across releases with care. CIP codes are as published; they haven't been mapped to CIP 2020 yet.
6. **Repayment rates exist only for data years 2009-2016.** CDR2 changes to CDR3 around 2011.
7. **The 46 Scorecard-only schools in `dim_institution`** have sector from Scorecard CONTROL only and no county or level.
8. **Community college transfer paths are not tracked in any file.** They need the modeled cohort described in the plan.
9. **No NC-level student debt time series exists in these sources yet.** See gap 1.

## Trades vs bachelor's (added Nov 26, 2026)

`mart.v_trade_vs_bachelor` puts each trade program's NC certificate and associate results next to the same-field bachelor's (where one exists, such as the BSN), all NC bachelor's, and the NC wage for the matching occupation. Measures: completers, earnings 1 and 5 years after completion, federal loan debt at completion (borrowers only), debt-to-earnings, and the share of students who borrow at the schools offering the program.

How to read it:

1. **"Typical" means a count-weighted average of program medians**, not a true median. Scorecard publishes medians per school program only.
2. **Coverage columns matter.** `earn5_coverage` is the share of completers whose program published 5-year earnings. `earnings_quality` / `debt_quality` say `ok`, `thin` (fewer than 3 programs, or under 25% coverage) or `no published ...`.
3. **Debt is thin for nearly every trade.** Only about 8 to 20% of students at the offering schools borrow, so most programs fall below Scorecard's privacy threshold. Debt figures describe the few borrowers, not the typical student.
4. **4-digit CIP pools trades together.** Scorecard cannot separate radiography from sonography, respiratory therapy, surgical tech and paramedic (all CIP 51.09); welding from machining (48.05); auto from diesel (47.06); dental hygiene from dental assisting (51.06, though hygiene is mostly the associate level and assisting the certificate); medical assisting from PTA (51.08); electrician from lineworker (46.03). The OEWS wage column is the only measure that differs within those groups.
5. **Scorecard and OEWS measure different things.** Scorecard: early-career earnings of federal aid recipients, including part-time work (this is why dental hygiene shows about $50k at 5 years against an NC occupation median near $98k). OEWS: annualised wages of everyone in the occupation at any experience level. Don't compute a premium between them; show them side by side.
6. **Large blind spots.** Registered apprenticeships (ApprenticeshipNC) and NCCCS non-credit continuing-education programs (most CDL, lineworker, BLET and EMT-basic training) are not in IPEDS or Scorecard at all. No public source gives NC apprenticeship completers' earnings, so they are not in the warehouse.
7. Earnings are nominal and come from the most-recent Scorecard release; the 1-year and 5-year measures describe different, earlier completion cohorts.
