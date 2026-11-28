# Project direction (decided Nov 26, 2026)

Target role: data analyst. Keep the engineering light (Postgres in Docker is enough).

Research questions, in priority order:
1. Headline: Does WHAT you study matter more than WHERE, for NC bachelor's graduates? (fact_field_outcomes, most-recent release, credlev 3, earn_mdn_4yr)
   First check: 39 majors offered at 5+ NC schools. Crude variance share: major ~45%, school ~35%.
   Example: Nursing median $81k with spread $69k-$96k; Computer Science median $93k with spread $36k-$196k.
2. Which NC programs leave students worse off than not going? (debt vs earnings premium over HS grads; dropouts with debt)
3. Is the community-college-to-UNC transfer path the best deal in NC? (modeled cost path vs outcomes)

Caveat to state: correlation, not causation (selection into schools and majors).
Deliverables: SQL analysis, Tableau Public dashboard (CSV exports from DBeaver), README / LinkedIn write-up.

## Update (Nov 27, 2026): debt-to-earnings flips the answer
On debt_to_earnings_4yr (623 bachelor's programs), eta-squared: school 0.59, major family (cip2) 0.24.
Working headline: "What you study sets your pay; where you go sets your debt."
Query: sql/stats_eta_squared.sql
Variance decomposition (adjusted R², individual majors vs schools, 623 programs; scripts/variance_decomp.py):
earnings major 0.62 vs school 0.33; debt school 0.67 vs major 0.14; DtE school 0.55 vs major 0.30.
