# SQL exercises: "Does what you study matter more than where?"

All three use one view, `mart.v_field_latest`. It has one row per school × major × credential from the latest Scorecard release.
Useful columns: `school`, `sector`, `cip4`, `major`, `credlev` (3 = bachelor's), `debt_median`, `earn_mdn_4yr` (median earnings 4 years after graduating), `debt_to_earnings_4yr`, `payback_years_4yr`, `at_risk`.

Stick to **bachelor's degrees** (`credlev = 3`) and rows where `earn_mdn_4yr is not null`. Blank earnings mean the program was too small to report, not $0.

Paste your query and its first few result rows back in the thread, and I'll review both.

---

## Exercise 1: What does each major typically pay?
For every bachelor's major offered at **5 or more** NC schools, show:
the major, the number of schools, the **median** of `earn_mdn_4yr` across those schools, and the lowest and highest.
Sort from highest-paying to lowest.

Hints:
- `group by major` plus `having count(*) >= 5`
- Postgres median: `percentile_cont(0.5) within group (order by earn_mdn_4yr)`

Check: you should get **39 majors**, with Computer Science at the top.

## Exercise 2: Where does the school matter most?
Using the same majors, add each major's **spread** (highest minus lowest) and **ratio** (highest ÷ lowest).
Sort by spread. Which majors have the biggest gap between schools, and which pay about the same everywhere?

Hints:
- `max(...) - min(...)` and `round(max(...) / min(...), 2)`
- Look at both ends of the list. The *small*-spread majors are half the story.

Think about it: a single outlier school can create a huge spread. How could you check that? (Try the 25th and 75th percentiles instead of min and max.)

## Exercise 3: Which schools add the most, regardless of major?
For every row, compute the school's **premium**: its `earn_mdn_4yr` minus the **average for that major across all NC schools**.
Then average the premium per school, for schools with 5 or more bachelor's majors reported. Sort from highest to lowest.

Hints:
- A window function gives each row its major's average without collapsing rows:
  `avg(earn_mdn_4yr) over (partition by cip4)`
- Put that in a CTE (`with x as (...)`) and then `group by school` on top of it.

Think about it: does a high premium mean the school *causes* higher pay, or that it admits students who would earn more anyway? You'll want a sentence on this in your write-up.

---

### Bonus (later)
- Repeat Exercise 2 with `debt_median` instead of earnings. Does debt vary by school more or less than pay does?
- Find every `at_risk` program (debt above 80% of a year's pay). What do they have in common?
