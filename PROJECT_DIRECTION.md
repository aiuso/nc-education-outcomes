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
