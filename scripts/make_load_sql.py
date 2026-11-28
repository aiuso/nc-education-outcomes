"""Generate sql/load.sql from the CSVs in clean/. usage: python -I make_load_sql.py OUTDIR"""
import sys, glob, os
import pandas as pd
out = sys.argv[1]
ints = {'unitid','acad_year','sc_data_year','gr_file_year','band_id','credlev','years_after_entry','first_year','last_year',
        'entry_cohort_4yr','entry_cohort_2yr','entry_cohort_approx','first_cohort_year'}
texts = {'cip4','cip2','opeid6','name','city','county','sector','level','system_name','label','cred_label','title','shock',
         'control_group','source','suppressed_cols','fos_file','pooled_completion_cohorts','carnegie_basic_2021'}
bools = {'degree_granting','hbcu','is_suppressed','stem_flag_approx'}
lines = ["-- Load NC degree warehouse CSVs into Postgres.",
         "-- Run from the folder that holds clean/:  psql -U postgres -f sql/load.sql",
         "-- Only the 15 core tables are dropped and rebuilt. Other mart tables (trades, high-school flows) are left alone,",
         "-- but views built on these tables are dropped by CASCADE: rerun sql/trades.sql afterwards if you use it.",
         "CREATE SCHEMA IF NOT EXISTS mart;", ""]
for f in sorted(glob.glob(os.path.join(out, 'clean', '*.csv'))):
    name = os.path.basename(f)
    if name.startswith('qa_'): continue
    t = name[:-4]; cols = pd.read_csv(f, nrows=1).columns
    typ = lambda c: 'text' if c in texts else 'boolean' if c in bools else 'integer' if c in ints else 'date' if c == 'date' else 'numeric'
    lines.append(f"DROP TABLE IF EXISTS mart.{t} CASCADE;")
    lines.append(f"CREATE TABLE mart.{t} (\n" + ",\n".join(f"  {c} {typ(c)}" for c in cols) + "\n);")
    lines.append(f"\\copy mart.{t} FROM 'clean/{name}' WITH (FORMAT csv, HEADER true, NULL '')\n")
lines.append("ALTER TABLE mart.dim_institution ADD PRIMARY KEY (unitid);\nALTER TABLE mart.dim_year ADD PRIMARY KEY (acad_year);\n"
             "ALTER TABLE mart.dim_income_band ADD PRIMARY KEY (band_id);\nALTER TABLE mart.dim_field ADD PRIMARY KEY (cip4);\n"
             "ALTER TABLE mart.dim_credential ADD PRIMARY KEY (credlev);\n\n-- analysis views\n\\ir views.sql")
os.makedirs(os.path.join(out, 'sql'), exist_ok=True)
open(os.path.join(out, 'sql', 'load.sql'), 'w').write("\n".join(lines) + "\n")
