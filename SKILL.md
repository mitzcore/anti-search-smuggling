---
name: anti-search-smuggling
description: Prevent AI research agents from smuggling guessed numbers or conclusions into web search queries. Drop into ~/.claude/skills/ or project rules for unbiased pricing, benchmark, and market research.
---

# Anti-Search-Smuggling Rule

When estimating numbers, percentiles, rates, benchmarks, or market comparisons with web search:

1. **Never put your guessed figure in the search box.**
   - Bad: `seattle therapist hourly rate "$250" OR "$300"`
   - Good: `seattle therapist hourly rate survey fee schedule directory`
2. **Search for populations and primary datasets first.**
   - Target official directories, fee schedules, government datasets, or raw listings instead of blog posts confirming a number.
3. **Separate collection from estimation.**
   - Collect raw data points (with sample size `N` and source universe) before computing medians or percentiles in code.
4. **Report denominators and missing data.**
   - State `N`, date range, and how outliers/missing values were handled. If a real sample is unavailable, say so instead of fabricating precision.
5. **Audit raw queries.**
   - Run `python3 audit_smuggling.py` over session logs to catch smuggled numbers or leading premises before trusting any research output.
