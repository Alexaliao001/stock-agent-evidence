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
  E2–E4 remain unverified. It also carries a separate, integrity-checked
  private-core E1 receipt.

The replay uses the fixture's logical timestamp instead of wall-clock time for
decisions, so the result digest, report, claim registry, and receipt are stable
for the same fixture and configuration. `benchmark.json` contains local
wall-clock measurements and therefore varies by machine.

## Two separate E1 evidence tracks

The claim registry deliberately keeps two tracks separate:

| Track | Publicly reproducible | What it supports |
|---|---:|---|
| `public-offline-replay` | Yes | This repository's eight-item synthetic replay, tests, and generated artifacts |
| `private-core-receipt` | No | A maintainer receipt bound to frozen private commit `1233f6fea0f26b9ec0f21e8301b537921e051beb` |

The private-core entry is explicitly `private-source receipt-only`. Its source
code and harness are not public, so the public can validate the receipt's
SHA-256 integrity but cannot reproduce those private checks from this
repository. It is marked:

- `offline_fixture_only=true`
- `real_codex_spawn=false`
- `live_e2e_pass=false`
- `goal_complete_pass=false`

The receipt records only these bounded checks: stdlib isolation `64/64`;
multi-root stress `3 rounds × 3 roots` with seed `20260720` and schedule
SHA-256 `39d5ef60310b5213db4b4fce582dd32f2e375e8b5896c00778319989a00acdc7`;
a slot lifecycle race with `3` workers, `6/6` succeeded slots, `0` pending,
all terminal, and clean locks; and contract lint over `50` regression cases
and `16` wave keys. The receipt also records the three exact verification
commands, the `2026-07-28` verification date, and the observed Python/platform
environment.
These numbers must not be combined with the public replay as if both were one
run.

The integrity-checked receipt source lives under
`stock_agent_evidence/receipts/`; it is an input to `claims.json`, not a fifth
generated output.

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

For the public track, E1 means that a fixed public commit can be checked by
tests/CI and that its offline artifacts can be reproduced. For the private
track, E1 is receipt-only and is not publicly reproducible. Neither track
promotes the private system's live runtime, providers, deployment, or business
outcomes.

| Level | Current status | Required next evidence |
|---|---|---|
| E1 | Public replay supported; private core receipt-only | Fixed public CI plus separately scoped private receipt |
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
