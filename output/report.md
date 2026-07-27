# Synthetic Research Pack Replay

- Fixture: `research-pack-v1`
- Logical as-of: `2026-07-28T16:00:00Z`
- Mode: `synthetic_offline_replay`
- Result SHA-256: `38e57c1d19722e64f8571efef3220b0fd5b704bd7da5714c2b82a0f9553fe1ab`
- `live_e2e_pass`: `false`

> Synthetic offline fixture only; not a live or canonical Stock-Agent run, not investment advice, and not evidence of deployment or user adoption.

A `PASS_RESEARCH_ONLY` record is suitable only for human review of this
synthetic pack. It is never an executable trade decision.

This report covers only the publicly reproducible offline fixture.
The separate private-core E1 entry in `claims.json` is receipt-only and
is not part of this replay.

## Summary

- Synthetic items: 8
- Research-only passes: 4
- Fail-closed records: 4

## Records

### 1. SYNTH-A

- Research question: Does a simulated catalyst have enough fresh corroboration for analyst review?
- Gate: **PASS_RESEARCH_ONLY**
- Allowed use: `human_review_of_synthetic_research_pack`
- Sources:
  - `synthetic_filing_extract` as of `2026-07-27T12:00:00Z` (fresh, 28.0h old)
  - `synthetic_news_digest` as of `2026-07-28T14:00:00Z` (fresh, 2.0h old)
  - `synthetic_price_snapshot` as of `2026-07-28T15:30:00Z` (fresh, 0.5h old)
- Evidence gaps:
  - None declared in this synthetic fixture.
- Risks:
  - Catalyst interpretation may be wrong despite fresh synthetic inputs.
  - Research-only pass cannot authorize a trade.
- Fail reasons:
  - None under the offline research-only gate.

### 2. SYNTH-B

- Research question: Can a simulated volatility setup be reviewed without a current spread snapshot?
- Gate: **FAIL_CLOSED**
- Allowed use: `none_fail_closed`
- Sources:
  - `synthetic_price_snapshot` as of `2026-07-28T15:20:00Z` (fresh, 0.67h old)
- Evidence gaps:
  - `critical` / `option_snapshot_absent`: No synthetic bid/ask or Greeks snapshot is present.
- Risks:
  - Spread and liquidity cannot be assessed.
  - The record must remain fail-closed.
- Fail reasons:
  - `missing_required_source:synthetic_option_snapshot`
  - `option_snapshot_absent`

### 3. SYNTH-C

- Research question: Is a simulated fundamental change supported by a fresh filing extract?
- Gate: **FAIL_CLOSED**
- Allowed use: `none_fail_closed`
- Sources:
  - `synthetic_filing_extract` as of `2026-07-15T16:00:00Z` (stale, 312.0h old)
  - `synthetic_price_snapshot` as of `2026-07-28T15:15:00Z` (fresh, 0.75h old)
- Evidence gaps:
  - None declared in this synthetic fixture.
- Risks:
  - The required filing extract is intentionally stale.
  - Old evidence may invert the research conclusion.
- Fail reasons:
  - `stale_required_source:synthetic_filing_extract`

### 4. SYNTH-D

- Research question: Can a simulated sector-relative move be queued for human review?
- Gate: **PASS_RESEARCH_ONLY**
- Allowed use: `human_review_of_synthetic_research_pack`
- Sources:
  - `synthetic_price_snapshot` as of `2026-07-28T15:10:00Z` (fresh, 0.83h old)
  - `synthetic_sector_snapshot` as of `2026-07-28T14:30:00Z` (fresh, 1.5h old)
- Evidence gaps:
  - None declared in this synthetic fixture.
- Risks:
  - Sector correlation can break under event risk.
  - Synthetic relative strength is not a forecast.
- Fail reasons:
  - None under the offline research-only gate.

### 5. SYNTH-E

- Research question: Can a simulated quality screen proceed without a fundamental snapshot?
- Gate: **FAIL_CLOSED**
- Allowed use: `none_fail_closed`
- Sources:
  - `synthetic_price_snapshot` as of `2026-07-28T15:00:00Z` (fresh, 1.0h old)
- Evidence gaps:
  - `critical` / `fundamentals_absent`: Required synthetic balance-sheet and earnings evidence is missing.
- Risks:
  - Quality cannot be evaluated from price evidence alone.
  - The record must remain fail-closed.
- Fail reasons:
  - `fundamentals_absent`
  - `missing_required_source:synthetic_fundamental_snapshot`

### 6. SYNTH-F

- Research question: Does a simulated risk-off signal have two fresh independent source types?
- Gate: **PASS_RESEARCH_ONLY**
- Allowed use: `human_review_of_synthetic_research_pack`
- Sources:
  - `synthetic_macro_snapshot` as of `2026-07-28T13:00:00Z` (fresh, 3.0h old)
  - `synthetic_price_snapshot` as of `2026-07-28T14:55:00Z` (fresh, 1.08h old)
- Evidence gaps:
  - None declared in this synthetic fixture.
- Risks:
  - Macro relationships can be non-stationary.
  - A research-only pass requires human interpretation.
- Fail reasons:
  - None under the offline research-only gate.

### 7. SYNTH-G

- Research question: Can a simulated technical divergence be reviewed with a noncritical news gap?
- Gate: **PASS_RESEARCH_ONLY**
- Allowed use: `human_review_of_synthetic_research_pack`
- Sources:
  - `synthetic_indicator_snapshot` as of `2026-07-28T14:50:00Z` (fresh, 1.17h old)
  - `synthetic_price_snapshot` as of `2026-07-28T14:50:00Z` (fresh, 1.17h old)
- Evidence gaps:
  - `warning` / `news_context_incomplete`: Synthetic news context is incomplete but is not required by this research-only gate.
- Risks:
  - Divergence may resolve through price rather than indicator reversal.
  - Missing context must be shown to the reviewer.
- Fail reasons:
  - None under the offline research-only gate.

### 8. SYNTH-H

- Research question: Can a low-priority simulated watch item proceed without a price snapshot?
- Gate: **FAIL_CLOSED**
- Allowed use: `none_fail_closed`
- Sources:
  - `synthetic_watchlist_note` as of `2026-07-28T10:00:00Z` (fresh, 6.0h old)
- Evidence gaps:
  - `critical` / `price_snapshot_absent`: No synthetic price snapshot is present.
- Risks:
  - Freshness and movement cannot be assessed.
  - The record must remain fail-closed.
- Fail reasons:
  - `missing_required_source:synthetic_price_snapshot`
  - `price_snapshot_absent`

## Limitations

- No network or provider call is performed.
- No real ticker, price, fundamental, filing, news, option, or broker data is used.
- This replay does not execute the private or canonical Stock-Agent workflow.
- Local replay timings cannot support a production performance or speedup claim.
- There is no independent operator, real-user adoption, or business-outcome evidence.
