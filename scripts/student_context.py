"""Context panel: who NC undergrads are and what they study.
Outputs (exports/):
  student_context_sector.csv  schools, undergraduate enrollment (Scorecard UGDS, most recent fall) and 2023-24 completions
                              by credential, per sector
  student_context_majors.csv  2023-24 completions by major (CIP 4-digit) and credential, all NC schools
Completions = IPEDSCOUNT2 in the Scorecard field-of-study file (awards to ALL students, not only aid recipients,
in year 2 of the pooled cohort = 2023-24 for the most-recent release)."""
import os, pandas as pd
root = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
P = lambda *a: os.path.join(root, *a)
inst = pd.read_csv(P('clean/dim_institution.csv'))[['unitid', 'sector']]
sc = pd.read_csv(P('raw_nc/scorecard/sc_inst_transfer_nc.csv')).merge(inst, left_on='UNITID', right_on='unitid', how='left')
sc = sc[sc.sector.isin(['UNC System', 'NCCCS', 'private nonprofit', 'for-profit'])]
f = pd.read_csv(P('clean/fact_field_outcomes.csv'), low_memory=False)
f = f[(f.fos_file == 'Most-Recent-Cohorts-Field-of-Study.csv') & f.credlev.isin([1, 2, 3])].copy()
f['cip4'] = f.cip4.astype(str).str.zfill(4)
f = f.merge(inst, on='unitid', how='left')
f = f[f.sector.isin(['UNC System', 'NCCCS', 'private nonprofit', 'for-profit'])]
cred = {1: 'certificates', 2: 'associate', 3: 'bachelors'}
comp = f.pivot_table(index='sector', columns='credlev', values='ipedscount2', aggfunc='sum').rename(columns=cred).add_prefix('completions_')
s = sc.groupby('sector').agg(schools=('UNITID', 'nunique'), undergrads=('UGDS', 'sum')).join(comp).reset_index()
s['share_of_undergrads'] = (s.undergrads / s.undergrads.sum()).round(3)
s.round(0).to_csv(P('exports/student_context_sector.csv'), index=False)
d = pd.read_csv(P('clean/dim_field.csv'), dtype={'cip4': str, 'cip2': str})
c = pd.read_csv(P('clean/dim_credential.csv'))
m = f.groupby(['cip4', 'credlev']).ipedscount2.sum().reset_index().merge(d[['cip4', 'title', 'cip2']], on='cip4', how='left')
m = m.merge(c, on='credlev', how='left').rename(columns={'title': 'major', 'cred_label': 'credential', 'ipedscount2': 'completions_2023_24'})
FAM = {'01': 'Agriculture', '03': 'Natural Resources & Conservation', '04': 'Architecture', '05': 'Area, Ethnic & Gender Studies',
       '09': 'Communication & Journalism', '10': 'Communications Technologies', '11': 'Computer & Information Sciences',
       '12': 'Personal & Culinary Services', '13': 'Education', '14': 'Engineering', '15': 'Engineering Technologies',
       '16': 'Foreign Languages', '19': 'Family & Consumer Sciences', '22': 'Legal Studies', '23': 'English',
       '24': 'Liberal Arts & General Studies', '25': 'Library Science', '26': 'Biological Sciences', '27': 'Mathematics & Statistics',
       '29': 'Military Technologies', '30': 'Interdisciplinary Studies', '31': 'Parks, Recreation & Fitness',
       '33': 'Citizenship Activities', '36': 'Leisure & Recreation', '37': 'Personal Awareness', '38': 'Philosophy & Religious Studies',
       '39': 'Theology & Religious Vocations', '40': 'Physical Sciences', '41': 'Science Technologies', '42': 'Psychology',
       '43': 'Law Enforcement, Security & Firefighting', '44': 'Public Administration & Social Services', '45': 'Social Sciences',
       '46': 'Construction Trades', '47': 'Mechanic & Repair Technologies', '48': 'Precision Production', '49': 'Transportation',
       '50': 'Visual & Performing Arts', '51': 'Health Professions', '52': 'Business & Marketing', '54': 'History'}
m['field'] = m.cip2.map(FAM).fillna('Other')  # CIP 2-digit family (short titles)
m['share_within_credential'] = (m.completions_2023_24 / m.groupby('credlev').completions_2023_24.transform('sum')).round(4)
m['rank_within_credential'] = m.groupby('credlev').completions_2023_24.rank(ascending=False, method='min').astype(int)
m.sort_values(['credlev', 'rank_within_credential'])[['credential', 'field', 'major', 'cip4', 'cip2', 'completions_2023_24',
    'share_within_credential', 'rank_within_credential']].to_csv(P('exports/student_context_majors.csv'), index=False)
print(s.to_string())
print(m[m.credlev == 3].groupby('field').completions_2023_24.sum().sort_values(ascending=False).head(12))
for k, v in cred.items():
    print(v); print(m[m.credlev == k].nsmallest(8, 'rank_within_credential')[['major', 'completions_2023_24', 'share_within_credential']].to_string(index=False))
