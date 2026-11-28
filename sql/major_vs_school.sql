-- Major vs school: share of variation explained (eta-squared = one-way R-squared), plus adjusted R-squared.
-- Adjusted R-squared penalises having many groups, so 139 majors vs 54 schools compare fairly.
with p as (
  select school, major,
         ln(earn_mdn_4yr)      as log_pay,
         ln(debt_median)       as log_debt,
         debt_to_earnings_4yr  as dte
  from mart.v_field_latest
  where credlev = 3 and debt_median is not null and earn_mdn_4yr is not null
),
long as (                                   -- one row per program x outcome x factor
  select o.outcome, f.factor, f.grp, o.y
  from p
  cross join lateral (values ('pay', p.log_pay), ('debt', p.log_debt), ('debt_to_earnings', p.dte)) o(outcome, y)
  cross join lateral (values ('major', p.major), ('school', p.school)) f(factor, grp)
),
g as (
  select outcome, factor, grp, y,
         avg(y) over (partition by outcome, factor, grp) as grp_mean,
         avg(y) over (partition by outcome, factor)      as all_mean
  from long
)
select outcome, factor, n_programs, n_groups, r2,
       round((1 - (1 - r2) * (n_programs - 1) / (n_programs - n_groups))::numeric, 3) as adj_r2
from (
select outcome, factor,
       count(*)                                                   as n_programs,
       count(distinct grp)                                        as n_groups,
       round((sum((grp_mean - all_mean)^2) / sum((y - all_mean)^2))::numeric, 3) as r2
from g
group by outcome, factor
) t
order by outcome, factor;

-- 2. Presentation table: adjusted R-squared as percentages (copy this one for slides/dashboards)
with p as (
  select school, major,
         ln(earn_mdn_4yr)      as log_pay,
         ln(debt_median)       as log_debt,
         debt_to_earnings_4yr  as dte
  from mart.v_field_latest
  where credlev = 3 and debt_median is not null and earn_mdn_4yr is not null
),
long as (                                   -- one row per program x outcome x factor
  select o.outcome, f.factor, f.grp, o.y
  from p
  cross join lateral (values ('pay', p.log_pay), ('debt', p.log_debt), ('debt_to_earnings', p.dte)) o(outcome, y)
  cross join lateral (values ('major', p.major), ('school', p.school)) f(factor, grp)
),
g as (
  select outcome, factor, grp, y,
         avg(y) over (partition by outcome, factor, grp) as grp_mean,
         avg(y) over (partition by outcome, factor)      as all_mean
  from long
),
final as (
select outcome, factor, n_programs, n_groups, r2,
       round((1 - (1 - r2) * (n_programs - 1) / (n_programs - n_groups))::numeric, 3) as adj_r2
from (
select outcome, factor,
       count(*)                                                   as n_programs,
       count(distinct grp)                                        as n_groups,
       round((sum((grp_mean - all_mean)^2) / sum((y - all_mean)^2))::numeric, 3) as r2
from g
group by outcome, factor
) t
)
select case outcome when 'pay' then 'Pay (4 yrs out)'
                    when 'debt' then 'Debt'
                    else 'Debt-to-earnings' end                        as "Outcome",
       round(100 * max(adj_r2) filter (where factor = 'major'))  || '%' as "Major explains",
       round(100 * max(adj_r2) filter (where factor = 'school')) || '%' as "School explains"
from final
group by outcome
order by case outcome when 'pay' then 1 when 'debt' then 2 else 3 end;
