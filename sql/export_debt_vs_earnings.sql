-- Export for Tableau: bachelor's programs with debt, earnings and sample sizes.
-- Save the result as Desktop\nc-data\csv\debt_vs_earnings-1795825230416.csv (the file Tableau reads).
select v.school, v.sector, v.major, v.cip2, v.stem_flag_approx,
       v.debt_median, v.earn_mdn_4yr, v.earners_4yr, v.debt_to_earnings_4yr,
       f.debt_all_stgp_eval_n as borrowers_n
from mart.v_field_latest v
join mart.fact_field_outcomes f
  on f.unitid = v.unitid and f.cip4 = v.cip4 and f.credlev = v.credlev
 and f.fos_file = 'Most-Recent-Cohorts-Field-of-Study.csv'
where v.credlev = 3 and v.debt_median is not null and v.earn_mdn_4yr is not null
order by school, major;
