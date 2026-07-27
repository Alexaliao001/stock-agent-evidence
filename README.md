# Stock-Agent Evidence

This repository is a small, public-ready evidence bundle for a software
engineering case study. It replays a fixed, integrity-checked fixture and
produces auditable artifacts without API keys or network access.

**Browser evidence demo:** https://alexaliao001.github.io/stock-agent-evidence/

> **Evidence boundary:** this is a synthetic, offline replay. It is not a live
> market-data run, not a canonical Stock-Agent run, not investment advice, and
> not evidence of production deployment, customer acceptance, user adoption,
> revenue, or performance improvement. `live_e2e_pass` is intentionally
> `false`.

## Ten-minute verification

Python 3.11 or newer is required.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python -m unittest discover -s tests -v
python -m stock_agent_evidence replay --fixture research-pack-v1
```

The required command writes:

- `output/run_receipt.json` — fixture hash, result digest, gate counts, and
  explicit live-system boundary.
- `output/benchmark.json` — at least three local offline replay timings, with
  no comparison or speedup claim.
- `output/report.md` — eight synthetic research records with priority,
  source-as-of times, evidence gaps, risks, and fail-closed decisions.
- `output/claims.json` — E1–E4 claim registry. Only E1 is currently supported;
  E2–E4 remain unverified.

The replay uses the fixture's logical timestamp instead of wall-clock time for
decisions, so the result digest, report, claim registry, and receipt are stable
for the same fixture and configuration. `benchmark.json` contains local
wall-clock measurements and therefore varies by machine.

## Failure behavior

The fixture stores a SHA-256 digest over its canonical payload. Editing the
fixture without updating its integrity block is rejected before replay.

An explicit failure can also be injected to inspect the fail-closed path:

```bash
python -m stock_agent_evidence replay \
  --fixture research-pack-v1 \
  --inject-failure late-write \
  --output injected-output
```

`late-write` models a stale generation attempting to update a result.
`missing-source` removes a required source. Both produce an explicit
`FAIL_CLOSED` record; neither calls an external service.

## What E1 means here

E1 means that a fixed public commit can be checked by tests/CI and that its
offline artifacts can be reproduced. It does **not** promote the private
system's runtime, providers, deployment, or business outcomes.

| Level | Current status | Required next evidence |
|---|---|---|
| E1 | Supported by fixture replay and tests | Fixed public commit and CI receipt |
| E2 | Not verified | Real provider canary with scope and timestamp |
| E3 | Not verified | Independent second-operator replay |
| E4 | Not verified | Repeated real-user use and measured outcomes |

## Development

```bash
python -m unittest discover -s tests -v
python -m stock_agent_evidence replay \
  --fixture research-pack-v1 \
  --rounds 3 \
  --output ci-output
```

No private source code, credentials, provider responses, brokerage data, or
personal information is included.
