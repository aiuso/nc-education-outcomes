-- Tuition over time, one row per school x year. Export each query to CSV for Tableau.
-- 1. Sticker price (in-state tuition + fees), nominal and 2024 dollars. IPEDS IC, 2000-01 to 2023-24.
select p.unitid, p.name as school, p.sector, p.level, p.acad_year,
       p.acad_year || '-' || lpad(((p.acad_year + 1) % 100)::text, 2, '0') as school_year,
       p.shock,
       p.tuition_fees_instate_nominal, p.tuition_fees_instate_2024,
       p.tuition_fees_outstate_2024, p.room_board_2024, p.cost_of_attendance_2024
from mart.v_price_real p
where p.tuition_fees_instate_2024 is not null
  and (p.sector in ('UNC System', 'NCCCS') or (p.sector in ('private nonprofit', 'for-profit') and p.level = '4-year'))
order by school, acad_year;

-- 2. Net price (after grants) by family income, 2024 dollars. IPEDS SFA, 2008-09 to 2022-23.
select n.unitid, n.name as school, n.sector, n.acad_year, n.band_id, n.family_income,
       n.net_price_nominal, n.net_price_2024
from mart.v_net_price_real n
where n.source = 'ipeds_sfa'
  and n.sector in ('UNC System', 'NCCCS', 'private nonprofit')
order by school, acad_year, band_id;
