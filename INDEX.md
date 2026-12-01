# NC Degree Project: master index

Everything for "College in North Carolina: Is It Worth the Investment?" in one place. Links are relative to this folder, `Desktop\nc-data\output` on your PC, and also work on GitHub. Updated Nov 27, 2026.

## Start here
| What | Link |
|---|---|
| Project plan (sources, schema, dashboard design) | [Claude Doc](https://claude.ai/artifact/YZP7Co9ubCFR6AoHP8Z9hJ) |
| Project direction: your chosen questions and the analyst focus | [PROJECT_DIRECTION.md](PROJECT_DIRECTION.md) |
| Data dictionary: every table and column, plus coverage gaps | [README.md](README.md) |
| SQL practice for "major vs school" | [SQL_EXERCISES.md](SQL_EXERCISES.md) |
| GitHub repo | [github.com/aiuso/nc-education-outcomes](https://github.com/aiuso/nc-education-outcomes) |

## Database setup (Postgres in Docker)
| Step | File / command |
|---|---|
| Start the database | `docker start ncdb` (first time: see README) |
| Build all core tables and views | [sql/load.sql](sql/load.sql): `docker exec -w /data ncdb psql -U postgres -f sql/load.sql` |
| Analysis views only (2024 dollars, debt-to-earnings, payback) | [sql/views.sql](sql/views.sql) |
| Stats: CI per field and eta-squared (major vs school) | [sql/stats_eta_squared.sql](sql/stats_eta_squared.sql) |
| Tableau export: debt vs earnings with sample sizes | [sql/export_debt_vs_earnings.sql](sql/export_debt_vs_earnings.sql) · [exports/debt_vs_earnings.csv](exports/debt_vs_earnings.csv) |
| Stats: major vs school variance decomposition (adjusted R²) | [scripts/variance_decomp.py](scripts/variance_decomp.py) |
| Stats in SQL: major vs school R² and adjusted R² (run in DBeaver) | [sql/major_vs_school.sql](sql/major_vs_school.sql) |
| Headline chart data: variance breakdown (major only / shared / school only / unexplained) | [exports/variance_breakdown.csv](exports/variance_breakdown.csv) (on your PC: Desktop\nc-data\csv) |
| Regression actual vs predicted, 9 models (for seeing R² in Tableau) | [exports/regression_fit.csv](exports/regression_fit.csv) (on your PC: Desktop\nc-data\csv) |
| Tuition over time: sticker (2000-01 to 2023-24) and net price by income (2008-09 to 2022-23), per school per year | [sql/export_tuition.sql](sql/export_tuition.sql), [exports/tuition_sticker.csv](exports/tuition_sticker.csv), [exports/tuition_net_price.csv](exports/tuition_net_price.csv) |
| Trade certificates vs bachelor's add-on | [sql/trades.sql](sql/trades.sql) (run after load.sql) |
| High school to UNC flows add-on | [sql/load_hs_flows.sql](sql/load_hs_flows.sql) |
| DBeaver connection | host `localhost`, port `5432`, db `postgres`, user `postgres`, password `nc` |

## Clean data (`clean/`)
| Table | What it holds |
|---|---|
| [dim_institution](clean/dim_institution.csv) | 289 NC schools: sector, level, HBCU, location |
| [dim_year](clean/dim_year.csv) | Years 1980-2026: NC unemployment, CPI factor to 2024 $, shock label |
| [dim_field](clean/dim_field.csv) / [dim_credential](clean/dim_credential.csv) / [dim_income_band](clean/dim_income_band.csv) | Majors, degree levels, family-income bands |
| [fact_price](clean/fact_price.csv) | Sticker tuition, fees, room and board, 2000-2023 |
| [fact_net_price](clean/fact_net_price.csv) | Net price by family income, 2008-2025 |
| [fact_aid_ipeds](clean/fact_aid_ipeds.csv) / [fact_aid_debt](clean/fact_aid_debt.csv) | Grants, Pell, borrowing, median debt |
| [fact_repayment](clean/fact_repayment.csv) | Default and repayment rates |
| [fact_completion](clean/fact_completion.csv) / [fact_completion_scorecard](clean/fact_completion_scorecard.csv) | Graduation and transfer-out rates |
| [fact_earnings_inst](clean/fact_earnings_inst.csv) | School-level earnings 6-11 years after entry |
| [fact_field_outcomes](clean/fact_field_outcomes.csv) | Debt and earnings by school × major × credential (about 70k rows) |
| [fact_nc_unemployment_monthly](clean/fact_nc_unemployment_monthly.csv) | NC unemployment rate, monthly since 1976 |
| [dim_trade_program](clean/dim_trade_program.csv) / [fact_occupation_wage_nc](clean/fact_occupation_wage_nc.csv) / [agg_trade_vs_bachelor](clean/agg_trade_vs_bachelor.csv) | Trades comparison (BLS NC wages) |
| [qa_nc_institution_counts](clean/qa_nc_institution_counts.csv) | Sanity check: NC schools per year |

## High school to UNC flows (`hs_flows/`)
| What | Link |
|---|---|
| Interactive map: Charlotte high schools to UNC campuses | [Artifact](https://claude.ai/artifact/WeqsaYJ53tBdjeaim3CgHH) · [local HTML](hs_flows/hs_unc_flow_map.html) |
| Clean tables | [dim_high_school](hs_flows/clean/dim_high_school.csv) · [fact_hs_unc_total](hs_flows/clean/fact_hs_unc_total.csv) · [fact_hs_unc_campus](hs_flows/clean/fact_hs_unc_campus.csv) · [fact_county_unc_campus](hs_flows/clean/fact_county_unc_campus.csv) |

## Scripts (`scripts/`)
| Script | Does |
|---|---|
| [etl_nc.py](scripts/etl_nc.py) | Rebuilds `clean/` from the raw downloads |
| [filter_sc.py](scripts/filter_sc.py) | Cuts the 4 GB of Scorecard files down to NC rows |
| [make_load_sql.py](scripts/make_load_sql.py) | Regenerates `sql/load.sql` from the CSVs |
| [etl_hs_flows.py](scripts/etl_hs_flows.py) / [build_hs_flow_map.py](scripts/build_hs_flow_map.py) | High school flows data and map |

## Provenance
| What | Link |
|---|---|
| Every input file with SHA-256 hash | [load_log.csv](load_log.csv) |
| Original download links | [download_list.txt](download_list.txt) |
| Raw downloads (all US schools, untouched) | `Desktop\nc-data\` on your PC (not in the repo) |
- [scripts/state_tuition.py](scripts/state_tuition.py) — national IPEDS IC_AY + HD → median in-state tuition & fees by state, public 4-year (Carnegie 15–23), 2000-01 to 2023-24, 2024 dollars
- [exports/state_tuition.csv](exports/state_tuition.csv) — output of the above, for the state heatmap (rank_cheapest: 1 = cheapest of 50 states + DC)
- [scripts/worse_off.py](scripts/worse_off.py) — Q3: program earnings (4 yrs after completion) vs NC high-school-grad benchmark ($29,344, ED/ACS), plus DtE; certificates, associate, bachelor's
- [exports/worse_off.csv](exports/worse_off.csv) — output of the above (status: Earns less than HS grad / High debt / Thin premium / OK; multi-campus chains collapsed)
- [scripts/transfer_path.py](scripts/transfer_path.py) — Q5 transfer path: cost of 4 yrs UNC vs 2 NCCCS + 2 UNC; UNC 4/6/8-yr award rates first-time vs transfer-in (IPEDS OM2023); NCCCS transfer pipeline (Scorecard institution file, Nov 2026)
- [exports/transfer_cost_paths.csv](exports/transfer_cost_paths.csv) · [exports/transfer_unc_outcomes.csv](exports/transfer_unc_outcomes.csv) · [exports/transfer_ncccs_pipeline.csv](exports/transfer_ncccs_pipeline.csv) · [exports/transfer_funnel.csv](exports/transfer_funnel.csv) — outputs of the above
- [raw_nc/ipeds/om2023_nc.csv](raw_nc/ipeds/om2023_nc.csv) — NC rows of IPEDS Outcome Measures OM2023 (national file downloaded to csv/om2023.csv)
- [raw_nc/scorecard/sc_inst_transfer_nc.csv](raw_nc/scorecard/sc_inst_transfer_nc.csv) — NC rows, transfer/outcome columns only, from Most-Recent-Cohorts-Institution.csv
- [scripts/student_context.py](scripts/student_context.py) — context panel: undergrad enrollment and 2023-24 completions by sector; completions by major and credential
- [exports/student_context_sector.csv](exports/student_context_sector.csv) · [exports/student_context_majors.csv](exports/student_context_majors.csv) — outputs of the above
