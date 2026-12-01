"""Q3: Which NC programs leave students worse off than not going?
Compares each program's median earnings 4 years after completion (Scorecard field of study,
most-recent release) with NC's high-school-graduate earnings threshold: $29,344, median earnings of
NC adults 25-34 with only a HS diploma (ACS 2018-22 5-yr PUMS), as published by ED for the
Financial Value Transparency / Gainful Employment rule, calculation year 2024 (Fed. Reg. 2024-31271).
Credentials: undergraduate certificate, associate, bachelor's. Output: exports/worse_off.csv"""
import os, pandas as pd
here = os.path.dirname(os.path.abspath(__file__)); root = os.path.join(here, '..')
HS = 29344
f = pd.read_csv(os.path.join(root, 'clean/fact_field_outcomes.csv'), low_memory=False)
f = f[(f.fos_file == 'Most-Recent-Cohorts-Field-of-Study.csv') & f.credlev.isin([1, 2, 3])].copy()
f['cip4'] = f.cip4.astype(str).str.zfill(4)
i = pd.read_csv(os.path.join(root, 'clean/dim_institution.csv'))[['unitid', 'name', 'sector']]
d = pd.read_csv(os.path.join(root, 'clean/dim_field.csv'), dtype={'cip4': str, 'cip2': str})
c = pd.read_csv(os.path.join(root, 'clean/dim_credential.csv'))
x = f.merge(i, on='unitid').merge(d, on='cip4', how='left').merge(c, on='credlev', how='left')
x = x.dropna(subset=['earn_mdn_4yr'])
o = pd.DataFrame({'school': x.name, 'sector': x.sector, 'credential': x.cred_label, 'major': x.title, 'cip2': x.cip2,
                  'earn_mdn_4yr': x.earn_mdn_4yr, 'earners_4yr': x.earn_count_wne_4yr,
                  'debt_median': x.debt_all_stgp_eval_mdn, 'borrowers_n': x.debt_all_stgp_eval_n})
# multi-campus chains report one combined figure for every branch: keep one row
key = ['credential', 'major', 'earn_mdn_4yr', 'earners_4yr']
o['n_campuses'] = o.groupby(key).school.transform('count')
o['school'] = o.groupby(key).school.transform(
    lambda s: s.iloc[0].rsplit('-', 1)[0].strip() + ' (all NC campuses)' if len(s) > 1 else s.iloc[0])
o = o.drop_duplicates(key)
o['hs_grad_benchmark'] = HS
o['premium_vs_hs'] = o.earn_mdn_4yr - HS
o['premium_pct'] = (o.premium_vs_hs / HS).round(3)
o['debt_to_earnings_4yr'] = (o.debt_median / o.earn_mdn_4yr).round(3)
o['below_hs_grad'] = o.earn_mdn_4yr < HS
o['at_risk_dte'] = o.debt_to_earnings_4yr > 0.8
o['status'] = 'OK'
o.loc[o.premium_pct < 0.15, 'status'] = 'Thin premium (<15% above HS)'
o.loc[o.at_risk_dte, 'status'] = 'High debt (DtE > 0.8)'
o.loc[o.below_hs_grad, 'status'] = 'Earns less than HS grad'
o['small_n'] = o.earners_4yr < 30
# debt-adjusted: subtract a standard 10-yr loan payment (about 6.5%: debt x 0.0114 per month).
# Missing debt = too few borrowers to report (common at community colleges): treated as $0, flagged.
o['debt_reported'] = o.debt_median.notna()
o['annual_loan_payment'] = (o.debt_median.fillna(0) * 0.0114 * 12).round(0)
o['pay_after_loans'] = o.earn_mdn_4yr - o.annual_loan_payment
o['gap_after_loans'] = o.pay_after_loans - HS
o['below_hs_after_loans'] = o.pay_after_loans < HS
o.sort_values('premium_vs_hs').to_csv(os.path.join(root, 'exports/worse_off.csv'), index=False)
print(len(o), 'programs'); print(pd.crosstab(o.credential, o.status, margins=True).to_string())
