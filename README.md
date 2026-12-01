# NC degree warehouse: data files

Data for "College in North Carolina: Is It Worth the Investment?"
Built Nov 25 to 26, 2026. Every file here covers North Carolina institutions only. The join key is the IPEDS `unitid`.

## Folder layout

| Path | What it holds |
|---|---|
| `clean/` | Star-schema CSVs, ready for `COPY` into Postgres (the tables are listed below) |
| `sql/load.sql` | Rebuilds the `mart` schema from scratch: creates every table with types and primary keys, runs `\copy` on every CSV, then runs `views.sql`. Tested on Postgres 16. |
| `sql/views.sql` | The analysis views (below). Safe to rerun on its own. |
| `SQL_EXERCISES.md` | Practice queries for the "major vs school" question |
| `raw_nc/ipeds/` | IPEDS HD, IC_AY, SFA, GR and GR200 rows for NC, all original columns, plus a `FILE_YEAR` column |
| `raw_nc/scorecard/` | Scorecard `MERGED*_PP.csv` (30 years) and field-of-study files (10), NC rows only, original columns. `data.yaml` is Scorecard's own data dictionary. |
| `raw_nc/fred/` | NCUR and CPIAUCSL as downloaded |
| `scripts/etl_nc.py` | Rebuilds `clean/` from the landing files (`python -I etl_nc.py --landing DIR --out DIR`). The landing folder holds `ipeds/*.zip`, `fred/*.csv` and `scorecard/*.csv`. |
| `scripts/filter_sc.py` | Cuts the full Scorecard CSVs down to NC rows. The full files total about 4 GB; the NC rows are about 120 MB. |
| `load_log.csv` | SHA-256 hash, size and timestamp for every input file |

Conventions: money is **nominal** dollars. Convert to real 2024 dollars in views with `dim_year.cpi_factor_2024`. Empty cells are NULL. Scorecard `PrivacySuppressed` cells are NULL and listed in `suppressed_cols` (or flagged with `is_suppressed`). They are never zero. Shares and rates are 0 to 1, except where a column note says otherwise.

## Sources

| Source | File(s) | Years obtained |
|---|---|---|
| College Scorecard, all data files | `College_Scorecard_Raw_Data_11022026.zip` from https://collegescorecard.ed.gov/data/ | MERGED 1996-97 to 2025-26; field of study 2014-15/2015-16 pooled to 2022-23/2023-24 pooled, plus most recent |
| IPEDS complete data files | https://nces.ed.gov/ipeds/datacenter/data/ (HD, ICyyyy_AY, SFAyyzz, GRyyyy, GR200_yy) | HD 2002-2024, IC_AY 2000-2023, SFA 2001-02 to 2022-23, GR 2000-2023, GR200 2008-2023 |
| FRED NCUR | https://fred.stlouisfed.org/series/NCUR | Jan 1976 to Oct 2026 |
| FRED CPIAUCSL | https://fred.stlouisfed.org/series/CPIAUCSL | used for July-to-June academic years through 2024-25 |

## Tables

### Dimensions

**dim_institution** (289 rows; key `unitid`). 243 schools come from IPEDS HD 2002-2024 (`source = ipeds_hd`), taking attributes from their latest year. Another 46 appear only in Scorecard 1996-2001 (`source = scorecard_only`); most are small schools that closed before 2002.
`opeid6`, `name`, `city`, `county`, `sector` (UNC System, NCCCS, private nonprofit, for-profit, public other, administrative unit, not reported), `level` (4-year, 2-year, less-than-2-year), `degree_granting`, `carnegie_basic_2021` (IPEDS C21BASIC code), `hbcu`, `system_name`, `latitude`, `longitude`, `first_year` and `last_year` (first and last file year in which the school appears).
Sector rule: public schools whose IPEDS system name is "University of North Carolina" are UNC System. Other public 2-year schools are NCCCS. The UNC System Office is tagged `administrative unit`. Attributes come from the latest year in which the school reported a control type. 5 satellite or extension sites never did (IPEDS sector 99) and are tagged `not reported`.
Check: 2024 has 138 degree-granting NC schools (16 UNC, 58 NCCCS, 50 private nonprofit, 12 for-profit, plus the System Office and 1 other public). Per-year counts are in `qa_nc_institution_counts.csv`.

**dim_year** (1980-2026; key `acad_year`; 2008 means 2008-09). `nc_unemp_rate` is the July-to-June mean of NCUR; `cpi_u_avg` is the July-to-June mean of CPI-U. `cpi_factor_2024` is the calendar-2024 CPI average divided by `cpi_u_avg`, so multiply nominal dollars by it to get 2024 dollars. `shock` is dotcom (2001), great_recession (2008, 2009), covid (2020) or none; it is used only to shade recession years on the tuition chart (the shocks angle was dropped Nov 30, 2026). A year is left NULL until all 12 months exist.

**dim_income_band** (`band_id` 1 to 5: $0-30k, $30-48k, $48-75k, $75-110k, $110k+). **dim_credential** (`credlev` 1 to 8, Scorecard labels). **dim_field** (337 CIP 4-digit codes in the NC field-of-study files). It has `title`, `cip2`, and `stem_flag_approx`, which is based only on the CIP 2-digit family. Swap in the DHS STEM list if you need a precise flag.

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
| fact_field_outcomes | unitid × cip4 × credlev × fos_file | completers (IPEDSCOUNT1/2), median and mean Stafford/Grad PLUS debt, Parent PLUS debt, 10-year payment, and median earnings at 1, 2, 4, 5 and 7 years with counts. `earn_count_gt_hs_*` are **counts** of graduates earning more than a high-school graduate; divide by `earn_count_wne_*` to get a share. | Scorecard field of study | 10 releases, 70,722 rows. Each release pools 2 completion cohorts (`pooled_completion_cohorts`, `first_cohort_year`). |
| fact_nc_unemployment_monthly | month | NC unemployment rate, seasonally adjusted | FRED NCUR | 1976-01 to 2026-10 |

## Analysis views (`sql/views.sql`)

| View | One row per | What it adds |
|---|---|---|
| `v_price_real` | school × year | Sticker tuition, room and board, and cost of attendance in 2024 dollars, plus sector and shock label |
| `v_net_price_real` | school × year × income band × source | Net price in 2024 dollars with the income-band label |
| `v_field_latest` | school × major × credential (latest release) | Median debt and earnings at 1, 4 and 5 years; share earning more than a HS grad; `debt_to_earnings_4yr`; `payback_years_4yr`; `at_risk` (ratio above 0.8). Dollars are nominal, since everyone in the release is one cohort. |
| `v_school_value` | school | Latest 10-year earnings and completer debt in 2024 dollars, debt-to-earnings, payback years, and the latest 150% graduation rate |

Payback years = debt ÷ (10% × (earnings − $22,590)), where $22,590 is 150% of the 2024 federal poverty guideline for one person (the income-driven repayment rule). Interest is ignored. The result is NULL when earnings are below $22,590. Averages of payback years are skewed by programs whose earnings sit just above that line, so use medians.
`v_school_value` pairs the completer debt and the 10-year earnings reported in the same Scorecard data year. Those describe different cohorts, so treat the ratio as indicative.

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

## Time labels for the analysis charts (added Nov 28, 2026)
- Bachelor's charts (v_field_latest): Scorecard most-recent field-of-study release (Nov 2026). Debt: 2022-23 & 2023-24 completers (per file name; confirm). Earnings: measured in CY2022 and CY2023 (per Scorecard FoS documentation), so 4-year earnings ≈ 2017-18/2018-19 completers and 5-year ≈ 2016-17/2017-18 (inferred).
- Trades sheet: same release, 5-year earnings; occupation wages BLS OEWS May 2025.
- Debt and earnings describe different graduating cohorts; dollars are nominal.
