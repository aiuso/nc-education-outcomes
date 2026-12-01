"""Q5: Is the community-college -> UNC transfer path the best deal?
Inputs:
  raw_nc/scorecard/sc_inst_transfer_nc.csv  NC rows + transfer/outcome columns from Scorecard
      Most-Recent-Cohorts-Institution.csv (Nov 2026 release)
  exports/tuition_sticker.csv, exports/tuition_net_price.csv  (sql/export_tuition.sql)
Outputs (exports/):
  transfer_cost_paths.csv     4 yrs at UNC vs 2 yrs NCCCS + 2 yrs UNC, by family income (net price) and sticker tuition
  transfer_unc_outcomes.csv   UNC: % earning an award within 4/6/8 yrs of entry, first-time vs transfer-in (full-time),
                              IPEDS Outcome Measures OM2023 (raw_nc/ipeds/om2023_nc.csv)
  transfer_ncccs_pipeline.csv NCCCS: transfer-out rate and % who transferred to a 4-yr AND completed within 8 yrs
  transfer_funnel.csv         per-100-students funnel from the pipeline medians
"""
import os, pandas as pd
root = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
P = lambda *a: os.path.join(root, *a)

# --- cost paths -------------------------------------------------------------
st = pd.read_csv(P('exports/tuition_sticker.csv'))
yr_s = st.acad_year.max()
tui = st[st.acad_year == yr_s].groupby('sector').tuition_fees_instate_2024.median()
npr = pd.read_csv(P('exports/tuition_net_price.csv'))
yr_n = npr.acad_year.max()
n = npr[(npr.acad_year == yr_n) & npr.sector.isin(['UNC System', 'NCCCS'])]
n = n.groupby(['band_id', 'family_income', 'sector']).net_price_2024.median().unstack('sector').reset_index()
rows = [{'measure': f'Sticker tuition & fees ({yr_s}-{str(yr_s+1)[2:]})', 'band_id': 0, 'family_income': 'Sticker price',
         'ncccs_per_year': tui['NCCCS'], 'unc_per_year': tui['UNC System']}]
for r in n.itertuples():
    rows.append({'measure': f'Net price incl. living costs ({yr_n}-{str(yr_n+1)[2:]})', 'band_id': r.band_id,
                 'family_income': r.family_income, 'ncccs_per_year': r.NCCCS, 'unc_per_year': r[4]})  # r: Index, band_id, family_income, NCCCS, UNC System
c = pd.DataFrame(rows)
c['path_4yr_unc'] = 4 * c.unc_per_year
c['path_2plus2'] = 2 * c.ncccs_per_year + 2 * c.unc_per_year
c['savings'] = c.path_4yr_unc - c.path_2plus2
c['savings_pct'] = (c.savings / c.path_4yr_unc).round(3)
c.round(0).to_csv(P('exports/transfer_cost_paths.csv'), index=False)

# --- outcomes ---------------------------------------------------------------
d = pd.read_csv(P('raw_nc/scorecard/sc_inst_transfer_nc.csv'))
i = pd.read_csv(P('clean/dim_institution.csv'))[['unitid', 'sector']]
d = d.merge(i, left_on='UNITID', right_on='unitid', how='left')
for col in d.columns:
    if col.isupper() and col not in ('INSTNM', 'STABBR'):
        d[col] = pd.to_numeric(d[col], errors='coerce')
# UNC: IPEDS Outcome Measures 2023-24 collection (OM2023; raw_nc/ipeds/om2023_nc.csv, NC rows of the national file).
# OMCHRT 10 = first-time full-time, 30 = not-first-time (transfer-in) full-time. OMAWDPn = % with an award n yrs after entry.
u = d[d.sector == 'UNC System'][['UNITID', 'INSTNM']]
om = pd.read_csv(P('raw_nc/ipeds/om2023_nc.csv'))
om = om[om.OMCHRT.isin([10, 30])].pivot(index='UNITID', columns='OMCHRT', values=['OMAWDP4', 'OMAWDP6', 'OMAWDP8', 'OMACHRT'])
om.columns = [f'{a}_{b}' for a, b in om.columns]
u = u.merge(om, left_on='UNITID', right_index=True, how='left')
u = pd.DataFrame({'school': u.INSTNM,
                  'award_4yr_first_time': u.OMAWDP4_10 / 100, 'award_4yr_transfer_in': u.OMAWDP4_30 / 100,
                  'award_6yr_first_time': u.OMAWDP6_10 / 100, 'award_6yr_transfer_in': u.OMAWDP6_30 / 100,
                  'award_8yr_first_time': u.OMAWDP8_10 / 100, 'award_8yr_transfer_in': u.OMAWDP8_30 / 100,
                  'cohort_first_time': u.OMACHRT_10, 'cohort_transfer_in': u.OMACHRT_30})
u['gap_transfer_minus_first_time'] = (u.award_8yr_transfer_in - u.award_8yr_first_time).round(4)
u['gap_6yr_transfer_minus_first_time'] = (u.award_6yr_transfer_in - u.award_6yr_first_time).round(4)
u['gap_4yr_transfer_minus_first_time'] = (u.award_4yr_transfer_in - u.award_4yr_first_time).round(4)
u.sort_values('gap_transfer_minus_first_time').to_csv(P('exports/transfer_unc_outcomes.csv'), index=False)
cc = d[d.sector == 'NCCCS']
cc = pd.DataFrame({'school': cc.INSTNM, 'undergrads': cc.UGDS, 'completion_150pct': cc.C150_L4,
                   'transfer_out_rate': cc.TRANS_L4, 'transferred_and_finished_4yr_8yrs': cc.COMP_4YR_TRANS_YR8_RT,
                   'transferred_and_finished_4yr_6yrs': cc.COMP_4YR_TRANS_YR6_RT})
cc.sort_values('transferred_and_finished_4yr_8yrs').to_csv(P('exports/transfer_ncccs_pipeline.csv'), index=False)

print(c.to_string())
w = lambda df, r, k: (df[r] * df[k]).sum() / df.loc[df[r].notna(), k].sum()
print('UNC weighted 8-yr award: first-time %.3f, transfer-in %.3f; schools where transfers do better: %d of %d'
      % (w(u, 'award_8yr_first_time', 'cohort_first_time'), w(u, 'award_8yr_transfer_in', 'cohort_transfer_in'),
         (u.gap_transfer_minus_first_time > 0).sum(), u.gap_transfer_minus_first_time.notna().sum()))
print('4-yr weighted: first-time %.3f, transfer-in %.3f; transfers better at %d of %d'
      % (w(u, 'award_4yr_first_time', 'cohort_first_time'), w(u, 'award_4yr_transfer_in', 'cohort_transfer_in'),
         (u.gap_4yr_transfer_minus_first_time > 0).sum(), u.gap_4yr_transfer_minus_first_time.notna().sum()))
print('6-yr weighted: first-time %.3f, transfer-in %.3f; transfers better at %d of %d'
      % (w(u, 'award_6yr_first_time', 'cohort_first_time'), w(u, 'award_6yr_transfer_in', 'cohort_transfer_in'),
         (u.gap_6yr_transfer_minus_first_time > 0).sum(), u.gap_6yr_transfer_minus_first_time.notna().sum()))
print('NCCCS medians:', cc[['transfer_out_rate', 'transferred_and_finished_4yr_8yrs', 'completion_150pct']].median().round(3).to_dict())
print('NCCCS enrollment-weighted transferred+finished 8yr: %.3f' % w(cc, 'transferred_and_finished_4yr_8yrs', 'undergrads'))

# --- funnel (per 100 community-college starters; medians across NCCCS colleges; the two rates use different cohorts) ---
f = pd.DataFrame({'step': [1, 2, 3],
                  'stage': ['Start at an NC community college', 'Transfer to another college (within 3 years)',
                            'Transfer to a 4-year school and finish (within 8 years)'],
                  'per_100_students': [100, round(cc.transfer_out_rate.median() * 100),
                                       round(cc.transferred_and_finished_4yr_8yrs.median() * 100)],
                  'source': ['', 'IPEDS GR transfer-out rate, first-time full-time, median of NCCCS colleges (Scorecard TRANS_L4)',
                             'Scorecard COMP_4YR_TRANS_YR8_RT, federal aid recipients, median of NCCCS colleges']})
f.to_csv(P('exports/transfer_funnel.csv'), index=False)
