with d as (
  select cip2, debt_to_earnings_4yr as r
  from mart.v_field_latest
  where credlev = 3 and debt_to_earnings_4yr is not null
)
select cip2, count(*) n, round(avg(r)::numeric,3) mean, round(stddev_samp(r)::numeric,3) sd,
  round((avg(r) - 1.96*stddev_samp(r)/sqrt(count(*)))::numeric,3) ci_low,
  round((avg(r) + 1.96*stddev_samp(r)/sqrt(count(*)))::numeric,3) ci_high
from d group by cip2 having count(*) >= 10 order by mean;

with d as (
  select cip2, debt_to_earnings_4yr as r from mart.v_field_latest
  where credlev = 3 and debt_to_earnings_4yr is not null
), g as (select cip2, avg(r) over (partition by cip2) gm, avg(r) over () om, r from d)
select count(*) n, count(distinct cip2) k,
  round((sum((gm-om)^2)/sum((r-om)^2))::numeric,3) eta_sq
from g;
