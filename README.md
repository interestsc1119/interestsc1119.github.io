# InterestSC Daily Investment Watch

Personal GitHub Pages dashboard for a daily, rules-based review of mainland China public mutual funds, major market indices, and Berkshire Hathaway's public US equity portfolio.

## Pages

- `index.html`: three risk-bucket fund watchlists with return, volatility, drawdown, and consistency scoring
- `market.html`: daily A-share, Hong Kong, and US index performance plus Berkshire's latest public Form 13F holdings
- `market.html#dividend100`: CSI Dividend Low Volatility 100 (930955), MA250, official historical P/E percentile, dividend yield and its observed-history percentile, valuation-first allocation observations, and a manual tranche-budget/cooldown check
- The former news and trending interface has been removed

## Daily automation

The workflow runs every day at **06:30 Beijing/Hong Kong time**, after the previous US close and after most mainland public-fund NAVs have been published.

GitHub Actions uses UTC:

```yaml
30 22 * * *
```

Each run:

1. Fetches and scores public funds, then cross-checks the latest NAV with Sina Finance.
2. Calculates eight major-index return and risk metrics from Sina/Yahoo history, with Tencent quote cross-checks.
3. Checks for Berkshire Hathaway's latest SEC Form 13F and compares it with the prior quarter.
4. Fetches 930955 price and rolling P/E history plus the PE1/DP1 indicator XLS exclusively from CSI. It generates a valuation-first daily JSON/Markdown report and a GitHub Actions run summary, without a second-source dependency.
5. Renders `index.html` and `market.html`, then commits updated data and HTML files. The render/publish steps can use cached fund/market data when another collector fails, so the dedicated index report can still update.

Form 13F is quarterly, can be filed up to 45 days after quarter-end, and covers only specified US-listed securities. The site labels the report and filing dates separately and does not present it as Buffett's personal or real-time trading activity. If SEC access is temporarily unavailable, the collector can use DATAROMA's organized 13F data and labels that fallback on the page.

## Project structure

```text
.
|-- .github/workflows/daily-update.yml
|-- data/
|   |-- dividend100.json
|   |-- dividend100.md
|   |-- dividend100_yield_history.json
|   |-- funds.json
|   |-- history.json
|   |-- market.json
|   `-- market_history.json
|-- scripts/
|   |-- dividend_strategy.py
|   |-- dividend_yield_history.py
|   |-- fetch_dividend100.py
|   |-- render_dividend100.py
|   |-- fetch_funds.py
|   |-- fetch_markets.py
|   |-- render_funds.py
|   `-- render_markets.py
|-- dividend100.template.html
|-- tests/test_dividend100.py
|-- tests/test_dividend_allocation.cjs
|-- assets/dividend-allocation.js
|-- config/dividend100_strategy.json
|-- fund.template.html
|-- market.template.html
|-- index.html
|-- market.html
`-- README.md
```

## Manual trigger

Open the repository's Actions tab, choose **Daily Fund & Market Watch Update**, and run the workflow manually.

## Dividend Low Volatility 100 rules

The annual line is the arithmetic mean of the latest 250 completed trading-session closes. Its 20-session change is a risk indicator, **not a purchase veto**. At the user's request, this module uses **CSI as its only data provider** for prices and valuations; other fund and market modules are unchanged. It still rejects incomplete current sessions, invalid values, contradictory duplicate dates, missing history, mismatched valuation dates, and data older than seven calendar days. Price history needs at least 270 sessions for MA250 and its 20-session change.

Allocation is valuation-first: after official data completeness/date/freshness checks, P/E at or below the **30th historical percentile**, official DP1 dividend yield at least **4%**, and a close at or below MA250 can prompt considering **one tranche**, even with a falling annual line. Falling below MA250 alone does not establish cheapness. Higher P/E ranks, an insufficient yield, or a price above MA250 do not trigger a purchase. The defaults are transparent, unbacktested example parameters in `config/dividend100_strategy.json`, not CSI recommendations or an estimate of fair value.

P/E ranks use the same CSI rolling-P/E history series within the preceding five calendar years, at most 1,250 valid sessions and at least 1,000. The empirical rank counts observations below the current value plus half the equal observations. The page shows actual dates and coverage. CSI's history API calls this field `peg`, but it is documented as rolling P/E, not the PEG growth ratio. DP1 (total-share-capital basis) is kept separate from DP2, and short dividend history is not called a five-year percentile. P/B and forward dividend sustainability are not automatically verified by this module.

CSI price history and its indicator XLS are two channels from **the same organization**, not independent sources. The page explicitly says **official single source, not independently verified**. There is no independent-reference endpoint, file, or purchase gate. Source availability is distinct from investment eligibility: missing/stale official data still pauses suggestions, but the absence of a second source does not. Different equal-weight/market-cap-weighted P/E or dividend definitions are not mixed.

Each run rebuilds the advice and its three condition results (P/E percentile, dividend yield, and position relative to MA250). The page prominently shows calculation time and underlying trading date. Repeated advice means the conditions have not changed, not that a different conclusion must be manufactured daily. Weekends and holidays retain the latest completed-session date.

### Dividend-yield historical percentile

The dividend-yield card uses **CSI DP1 (total share capital, percentage units)** only. Its empirical percentile is `(count below current + 0.5 × count equal to current) / sample count × 100`, including the current session. A higher percentile means the current dividend yield is higher relative to the observed sample; unlike P/E, a higher rank is the higher-yield direction. It is not a return forecast or a guarantee of dividend sustainability.

The public `930955indicator.xls` currently returns only 20 recent sessions, not a five-year series. Each daily run saves and merges all observed sessions into `data/dividend100_yield_history.json`; it never reconstructs yields from P/E, prices, ETF distributions, or a different weighting method. Prior sessions are retained when they disappear from the rolling XLS. Identical dates count once. Conflicting duplicates within a delivery are rejected; later official revisions replace the old value and are recorded in the revision log. Archive identity, basis, units, and dates are checked before writing, and an invalid archive is not silently overwritten.

With at least 20 valid observations, the card displays an **observed-sample percentile**, its actual date range, session count, and an explicit **not a five-year percentile** warning. Computation uses at most 1,250 observations within the preceding five calendar years. Only after at least 1,000 observations spanning at least four years are collected does it label the result a near-five-year window; actual coverage remains visible. Insufficient history, missing/misaligned current values, stale data, and archive errors do not produce a numeric rank. This indicator is **display-only**: existing purchase conditions and budget rules are unchanged, and a percentile-archive problem does not block otherwise valid allocation observations.

The manual budget check caps each tranche at **20% of the user's dedicated 930955 budget** and at the remaining budget, with at least **30 calendar days** between purchases. This percentage is not of the user's entire portfolio. Users must enter their actual cumulative spending and last purchase date and confirm long-term funds, risk tolerance, and fund/dividend checks. The page does not know real holdings, place orders, or save/upload those entries. A daily allocation-zone signal is not a daily buy instruction. Budget rules can also be adjusted in the strategy configuration after considering personal circumstances.

The price index excludes dividend reinvestment, and index points are not ETF prices. A historically low P/E does not guarantee future returns; dividends can be reduced.

The module updates with the existing 06:30 Beijing/Hong Kong workflow. `data/dividend100.md` is also shown in each GitHub Actions run summary. Website updates and run summaries do not send external email/WeChat notifications; those require an explicitly configured channel.

Run the rule and budget checks with `python -m unittest discover -s tests -v` and `node tests/test_dividend_allocation.cjs`. The data collector requires `xlrd==2.0.2` to parse CSI's official XLS.

## Methodology and limitations

This dashboard is an educational screening and research tool, not an investment adviser. Historical return, volatility, drawdown, public holdings, and portfolio changes do not predict future performance. Before making a decision, read official product documents and company filings, verify fees and risks, and match any investment to your own risk tolerance and time horizon.

## Stable-fund historical-quality screening

The stable bucket now audits three calendar years of available daily total-return
history before peer scoring. The raw ranking returns and latest NAV cross-check
are unchanged. Date-matched, sufficiently complete records are required; the
initial review threshold is an absolute daily return of 3%, configured in
`config/fund_history_events.json`. A spike is a review flag, not a determination
of a large redemption. The dated, source-backed registry applies only to the
exact share class and its active three-year lookback. A verified non-distorting
distribution or split can be recorded by exact date; unknown events are held
for review. Confirmed events, unreviewed spikes, and incomplete histories are
removed from the comparable pool; their original figures remain available in
the separate review section. The collector refills the audited stable candidate
pool from subsequent candidates up to a bounded request budget; fewer than five
qualify rather than lowering the criteria. The risk metrics still use up to
400 calendar days of history and are labeled with their actual sample dates.
The double-source check verifies only the latest unit NAV, not the history or
the ranking. This screening does not affect the 930955 index module.

### Daily-update failure isolation

A bucket whose ranking request fails visibly preserves only the last usable
watchlist, labels its NAV confirmation and observation as pending, and does
not mark stale scores as newly computed. A stable cache cannot reintroduce
unaudited or documented-redemption share classes. If every ranking bucket
fails, the existing fund report remains untouched and the collector exits
with an error. Other independent collectors and safe rendering can run after
an individual collector fails, provided regression checks pass; GitHub keeps
the failed step visible. The cron schedule and investment checks are unchanged.
