-- High school -> UNC campus tables (Charlotte region). Run from nc-degree-data/ after load.sql.
-- Built by scripts/etl_hs_flows.py. hs_id is a surrogate key; ncessch is the NCES school id.
DROP TABLE IF EXISTS mart.dim_high_school CASCADE;
CREATE TABLE mart.dim_high_school (
  hs_id integer PRIMARY KEY,
  district text,
  hs_name text,
  ncessch text,
  ccd_name text,
  county text,
  city text,
  latitude numeric,
  longitude numeric,
  charter integer,
  enrollment_2023 numeric,
  match text,
  county_fips text
);
\copy mart.dim_high_school FROM 'hs_flows/clean/dim_high_school.csv' WITH (FORMAT csv, HEADER true, NULL '')

-- Freshmen at any of the 16 UNC universities, per high school and fall entering class
DROP TABLE IF EXISTS mart.fact_hs_unc_total;
CREATE TABLE mart.fact_hs_unc_total (
  hs_id integer REFERENCES mart.dim_high_school,
  fall_year integer,
  applied integer,
  admitted integer,
  enrolled integer,
  PRIMARY KEY (hs_id, fall_year)
);
\copy mart.fact_hs_unc_total FROM 'hs_flows/clean/fact_hs_unc_total.csv' WITH (FORMAT csv, HEADER true, NULL '')

-- Per campus: UNC Charlotte for every school; all 16 campuses for 8 CMS schools
DROP TABLE IF EXISTS mart.fact_hs_unc_campus;
CREATE TABLE mart.fact_hs_unc_campus (
  hs_id integer REFERENCES mart.dim_high_school,
  unitid integer REFERENCES mart.dim_institution,
  fall_year integer,
  applied integer,
  admitted integer,
  enrolled integer,
  PRIMARY KEY (hs_id, unitid, fall_year)
);
\copy mart.fact_hs_unc_campus FROM 'hs_flows/clean/fact_hs_unc_campus.csv' WITH (FORMAT csv, HEADER true, NULL '')

-- New first-time freshmen by county of origin x campus (all school types in the county)
DROP TABLE IF EXISTS mart.fact_county_unc_campus;
CREATE TABLE mart.fact_county_unc_campus (
  county_fips text,
  county text,
  unitid integer REFERENCES mart.dim_institution,
  fall_year integer,
  new_freshmen integer,
  PRIMARY KEY (county_fips, unitid, fall_year)
);
\copy mart.fact_county_unc_campus FROM 'hs_flows/clean/fact_county_unc_campus.csv' WITH (FORMAT csv, HEADER true, NULL '')
