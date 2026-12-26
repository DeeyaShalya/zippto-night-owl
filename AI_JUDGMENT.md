# AI judgment

**Where AI helped.** Claude (Anthropic) profiled the data and wrote the cleaning SQL, analysis, dashboards, report and memo.

**How it was checked.** All 12 answers are rebuilt in pandas without the SQL pipeline and asserted equal (analysis/checks.py). This is a consistency check by the same AI, so it cannot catch a shared wrong assumption.

**Where it was wrong.** An early version of the experiment code checked balance only on pre-launch orders, GMV and signup date, and missed that the share of previously active users differs between groups. A post-stratified estimate was added. It also built a Tableau workbook with tags that the installed Tableau version rejected, although the file had passed a newer published schema.

**Judgment calls to question.** Refunds are left out of margin, following the cost sheet (the sensitivity is shown). Duplicates are defined by order_id and status, not identical rows. The two-city plan is a projection, not a tested result.
