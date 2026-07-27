"""Integrity-checked synthetic replay and evidence bundle generation."""

from __future__ import annotations

import copy
import hashlib
import json
import platform
import statistics
import time
from datetime import datetime
from importlib import resources
from pathlib import Path
from typing import Any


MODE = "synthetic_offline_replay"
DISCLAIMER = (
    "Synthetic offline fixture only; not a live or canonical Stock-Agent run, "
    "not investment advice, and not evidence of deployment or user adoption."
)
REGISTERED_FIXTURES = {"research-pack-v1"}
PRIVATE_CORE_RECEIPT = "private-core-e1-1233f6f"
PRIVATE_CORE_COMMIT = "1233f6fea0f26b9ec0f21e8301b537921e051beb"
PRIVATE_CORE_VERIFIED_ON = "2026-07-28"
PRIVATE_CORE_VERIFICATION_ENVIRONMENT = {
    "python": "3.14.5",
    "platform": "Darwin arm64",
}
PRIVATE_CORE_COMMANDS = [
    "python3 tests/run_stdlib_test_suite.py --all",
    (
        "python3 scripts/stress_stock_agent_concurrency.py "
        "--rounds 3 --roots 3 --max-wall-seconds 180"
    ),
    "python3 scripts/contract_lint.py --json",
]
PRIVATE_CORE_BOUNDARIES = {
    "private_source_receipt_only": True,
    "offline_fixture_only": True,
    "real_codex_spawn": False,
    "live_e2e_pass": False,
    "goal_complete_pass": False,
}
PRIVATE_CORE_VERIFICATION_RECEIPTS = {
    "stdlib_isolation": {
        "passed": 64,
        "total": 64,
        "status": "pass",
    },
    "multi_root_stress": {
        "rounds": 3,
        "roots_per_round": 3,
        "total_root_runs": 9,
        "seed": 20260720,
        "schedule_sha256": (
            "39d5ef60310b5213db4b4fce582dd32f"
            "2e375e8b5896c00778319989a00acdc7"
        ),
        "status": "pass",
    },
    "slot_lifecycle_race": {
        "workers": 3,
        "nominal_slots": 6,
        "succeeded": 6,
        "pending": 0,
        "all_terminal": True,
        "locks_clean": True,
        "status": "pass",
    },
    "contract_lint": {
        "regression_cases": 50,
        "wave_keys": 16,
        "status": "pass",
    },
}


class EvidenceError(RuntimeError):
    """Base error for invalid evidence inputs."""


class FixtureIntegrityError(EvidenceError):
    """Raised when a fixture does not match its declared digest."""


class ReceiptIntegrityError(EvidenceError):
    """Raised when a private-source receipt fails integrity or boundary checks."""


def _canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _fixture_payload(fixture: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in fixture.items() if key != "integrity"}


def _read_fixture_text(fixture_spec: str) -> tuple[str, str]:
    candidate = Path(fixture_spec)
    if candidate.is_file():
        return candidate.read_text(encoding="utf-8"), str(candidate.resolve())
    if fixture_spec not in REGISTERED_FIXTURES:
        raise EvidenceError(
            f"unknown fixture {fixture_spec!r}; expected one of "
            f"{sorted(REGISTERED_FIXTURES)} or a JSON file path"
        )
    fixture_resource = resources.files("stock_agent_evidence").joinpath(
        "fixtures", f"{fixture_spec}.json"
    )
    return fixture_resource.read_text(encoding="utf-8"), fixture_spec


def load_fixture(fixture_spec: str) -> tuple[dict[str, Any], str, str]:
    """Load a fixture, verify its canonical SHA-256, and return its metadata."""

    raw_text, source_label = _read_fixture_text(fixture_spec)
    try:
        fixture = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise EvidenceError(f"fixture is not valid JSON: {exc}") from exc

    integrity = fixture.get("integrity", {})
    if integrity.get("algorithm") != "sha256":
        raise FixtureIntegrityError("fixture must declare sha256 integrity")
    expected = integrity.get("payload_sha256")
    actual = _sha256_text(_canonical_json(_fixture_payload(fixture)))
    if expected != actual:
        raise FixtureIntegrityError(
            f"fixture integrity mismatch: expected {expected}, calculated {actual}"
        )

    metadata = fixture.get("metadata", {})
    if metadata.get("synthetic") is not True or metadata.get("mode") != MODE:
        raise EvidenceError("fixture must be explicitly synthetic and offline")
    items = fixture.get("items")
    if not isinstance(items, list) or len(items) != 8:
        raise EvidenceError("research-pack-v1 must contain exactly 8 synthetic items")
    return fixture, actual, source_label


def _read_private_core_receipt_text(
    receipt_spec: str | None,
) -> tuple[str, str]:
    if receipt_spec is not None:
        candidate = Path(receipt_spec)
        if candidate.is_file():
            return candidate.read_text(encoding="utf-8"), str(candidate.resolve())
        if receipt_spec != PRIVATE_CORE_RECEIPT:
            raise EvidenceError(
                f"unknown private-core receipt {receipt_spec!r}; expected "
                f"{PRIVATE_CORE_RECEIPT!r} or a JSON file path"
            )
    receipt_resource = resources.files("stock_agent_evidence").joinpath(
        "receipts", f"{PRIVATE_CORE_RECEIPT}.json"
    )
    return receipt_resource.read_text(encoding="utf-8"), PRIVATE_CORE_RECEIPT


def load_private_core_receipt(
    receipt_spec: str | None = None,
) -> tuple[dict[str, Any], str, str]:
    """Load and validate the bounded receipt for the frozen private commit."""

    raw_text, source_label = _read_private_core_receipt_text(receipt_spec)
    try:
        receipt = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise EvidenceError(f"private-core receipt is not valid JSON: {exc}") from exc

    integrity = receipt.get("integrity", {})
    if integrity.get("algorithm") != "sha256":
        raise ReceiptIntegrityError("private-core receipt must declare sha256 integrity")
    expected = integrity.get("payload_sha256")
    actual = _sha256_text(_canonical_json(_fixture_payload(receipt)))
    if expected != actual:
        raise ReceiptIntegrityError(
            "private-core receipt integrity mismatch: "
            f"expected {expected}, calculated {actual}"
        )

    if receipt.get("source_commit") != PRIVATE_CORE_COMMIT:
        raise ReceiptIntegrityError(
            f"private-core receipt must bind commit {PRIVATE_CORE_COMMIT}"
        )
    if receipt.get("verified_on") != PRIVATE_CORE_VERIFIED_ON:
        raise ReceiptIntegrityError(
            f"private-core receipt must bind verification date "
            f"{PRIVATE_CORE_VERIFIED_ON}"
        )
    if (
        receipt.get("verification_environment")
        != PRIVATE_CORE_VERIFICATION_ENVIRONMENT
    ):
        raise ReceiptIntegrityError(
            "private-core receipt verification environment changed"
        )
    if receipt.get("commands") != PRIVATE_CORE_COMMANDS:
        raise ReceiptIntegrityError(
            "private-core receipt verification commands changed"
        )
    if receipt.get("evidence_mode") != "private-source receipt-only":
        raise ReceiptIntegrityError(
            "private-core evidence mode must remain private-source receipt-only"
        )
    if receipt.get("boundaries") != PRIVATE_CORE_BOUNDARIES:
        raise ReceiptIntegrityError(
            "private-core receipt boundary flags do not match the frozen scope"
        )
    if (
        receipt.get("verification_receipts")
        != PRIVATE_CORE_VERIFICATION_RECEIPTS
    ):
        raise ReceiptIntegrityError(
            "private-core verification receipts do not match the frozen scope"
        )
    return receipt, actual, source_label


def _parse_timestamp(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _apply_injection(fixture: dict[str, Any], injection: str | None) -> None:
    if injection is None:
        return
    first_item = fixture["items"][0]
    if injection == "late-write":
        first_item["evidence_gaps"].append(
            {
                "code": "injected_late_write",
                "severity": "critical",
                "detail": "Injected stale-generation write was discarded.",
            }
        )
        first_item["risks"].append(
            "Injected late write requires fail-closed handling."
        )
    elif injection == "missing-source":
        first_item["sources"] = [
            source
            for source in first_item["sources"]
            if source["kind"] != first_item["required_source_kinds"][0]
        ]
        first_item["risks"].append(
            "Injected required-source removal requires fail-closed handling."
        )
    else:
        raise EvidenceError(f"unsupported failure injection: {injection}")


def replay_fixture(
    fixture: dict[str, Any],
    fixture_digest: str,
    injection: str | None = None,
) -> dict[str, Any]:
    """Replay a verified fixture using its logical time and fail-closed rules."""

    working = copy.deepcopy(fixture)
    _apply_injection(working, injection)
    metadata = working["metadata"]
    logical_as_of = _parse_timestamp(metadata["logical_as_of"])
    records: list[dict[str, Any]] = []

    for item in sorted(working["items"], key=lambda value: value["priority"]):
        required = set(item["required_source_kinds"])
        present = {source["kind"] for source in item["sources"]}
        fail_reasons = [
            gap["code"]
            for gap in item["evidence_gaps"]
            if gap["severity"] == "critical"
        ]
        fail_reasons.extend(
            f"missing_required_source:{kind}" for kind in sorted(required - present)
        )

        source_timeline = []
        for source in sorted(item["sources"], key=lambda value: value["kind"]):
            age_hours = (
                logical_as_of - _parse_timestamp(source["as_of"])
            ).total_seconds() / 3600
            freshness = "fresh"
            if age_hours > source["max_age_hours"]:
                freshness = "stale"
                if source["kind"] in required:
                    fail_reasons.append(f"stale_required_source:{source['kind']}")
            source_timeline.append(
                {
                    "kind": source["kind"],
                    "as_of": source["as_of"],
                    "freshness": freshness,
                    "age_hours": round(age_hours, 2),
                }
            )

        fail_reasons = sorted(set(fail_reasons))
        gate_status = "FAIL_CLOSED" if fail_reasons else "PASS_RESEARCH_ONLY"
        records.append(
            {
                "symbol": item["symbol"],
                "synthetic": True,
                "research_priority": item["priority"],
                "research_question": item["research_question"],
                "source_timeline": source_timeline,
                "evidence_gaps": item["evidence_gaps"],
                "risks": item["risks"],
                "gate_status": gate_status,
                "fail_reasons": fail_reasons,
                "allowed_use": (
                    "human_review_of_synthetic_research_pack"
                    if gate_status == "PASS_RESEARCH_ONLY"
                    else "none_fail_closed"
                ),
            }
        )

    pass_count = sum(
        record["gate_status"] == "PASS_RESEARCH_ONLY" for record in records
    )
    result = {
        "schema_version": "1.0",
        "fixture_id": metadata["fixture_id"],
        "mode": MODE,
        "disclaimer": DISCLAIMER,
        "logical_as_of": metadata["logical_as_of"],
        "fixture_payload_sha256": fixture_digest,
        "configuration": {
            "network_access": False,
            "provider_calls": 0,
            "failure_injection": injection,
        },
        "summary": {
            "synthetic_items": len(records),
            "pass_research_only": pass_count,
            "fail_closed": len(records) - pass_count,
            "live_e2e_pass": False,
        },
        "records": records,
    }
    result["result_sha256"] = _sha256_text(_canonical_json(result))
    return result


def render_report(result: dict[str, Any]) -> str:
    lines = [
        "# Synthetic Research Pack Replay",
        "",
        f"- Fixture: `{result['fixture_id']}`",
        f"- Logical as-of: `{result['logical_as_of']}`",
        f"- Mode: `{result['mode']}`",
        f"- Result SHA-256: `{result['result_sha256']}`",
        f"- `live_e2e_pass`: `{str(result['summary']['live_e2e_pass']).lower()}`",
        "",
        f"> {result['disclaimer']}",
        "",
        "A `PASS_RESEARCH_ONLY` record is suitable only for human review of this",
        "synthetic pack. It is never an executable trade decision.",
        "",
        "This report covers only the publicly reproducible offline fixture.",
        "The separate private-core E1 entry in `claims.json` is receipt-only and",
        "is not part of this replay.",
        "",
        "## Summary",
        "",
        f"- Synthetic items: {result['summary']['synthetic_items']}",
        f"- Research-only passes: {result['summary']['pass_research_only']}",
        f"- Fail-closed records: {result['summary']['fail_closed']}",
        "",
        "## Records",
        "",
    ]
    for record in result["records"]:
        lines.extend(
            [
                f"### {record['research_priority']}. {record['symbol']}",
                "",
                f"- Research question: {record['research_question']}",
                f"- Gate: **{record['gate_status']}**",
                f"- Allowed use: `{record['allowed_use']}`",
                "- Sources:",
            ]
        )
        for source in record["source_timeline"]:
            lines.append(
                f"  - `{source['kind']}` as of `{source['as_of']}` "
                f"({source['freshness']}, {source['age_hours']}h old)"
            )
        lines.append("- Evidence gaps:")
        if record["evidence_gaps"]:
            for gap in record["evidence_gaps"]:
                lines.append(
                    f"  - `{gap['severity']}` / `{gap['code']}`: {gap['detail']}"
                )
        else:
            lines.append("  - None declared in this synthetic fixture.")
        lines.append("- Risks:")
        for risk in record["risks"]:
            lines.append(f"  - {risk}")
        lines.append("- Fail reasons:")
        if record["fail_reasons"]:
            for reason in record["fail_reasons"]:
                lines.append(f"  - `{reason}`")
        else:
            lines.append("  - None under the offline research-only gate.")
        lines.append("")
    lines.extend(
        [
            "## Limitations",
            "",
            "- No network or provider call is performed.",
            "- No real ticker, price, fundamental, filing, news, option, or broker data is used.",
            "- This replay does not execute the private or canonical Stock-Agent workflow.",
            "- Local replay timings cannot support a production performance or speedup claim.",
            "- There is no independent operator, real-user adoption, or business-outcome evidence.",
            "",
        ]
    )
    return "\n".join(lines)


def run_benchmark(
    fixture: dict[str, Any],
    fixture_digest: str,
    rounds: int,
    injection: str | None,
) -> dict[str, Any]:
    if rounds < 3:
        raise EvidenceError("benchmark requires at least 3 rounds")
    results = []
    for round_number in range(1, rounds + 1):
        started = time.perf_counter_ns()
        replay = replay_fixture(fixture, fixture_digest, injection)
        elapsed_ms = (time.perf_counter_ns() - started) / 1_000_000
        results.append(
            {
                "round": round_number,
                "elapsed_ms": round(elapsed_ms, 3),
                "result_sha256": replay["result_sha256"],
                "synthetic_items": replay["summary"]["synthetic_items"],
            }
        )
    durations = [result["elapsed_ms"] for result in results]
    digests = {result["result_sha256"] for result in results}
    return {
        "schema_version": "1.0",
        "evidence_track": "public-offline-replay",
        "benchmark_kind": "local_offline_replay_microbenchmark",
        "mode": MODE,
        "fixture_payload_sha256": fixture_digest,
        "rounds": rounds,
        "all_result_digests_equal": len(digests) == 1,
        "result_sha256": results[0]["result_sha256"],
        "results": results,
        "summary_ms": {
            "min": min(durations),
            "median": statistics.median(durations),
            "max": max(durations),
        },
        "environment": {
            "python": platform.python_version(),
            "implementation": platform.python_implementation(),
            "platform": platform.platform(),
        },
        "comparison_claim_allowed": False,
        "limitations": [
            "Local wall-clock measurements vary by machine and load.",
            "No historical runtime or different workload is used as a baseline.",
            "These timings do not measure live providers or the canonical system.",
        ],
    }


def build_claims(
    result: dict[str, Any],
    benchmark: dict[str, Any],
    private_core_receipt: dict[str, Any] | None = None,
    private_core_receipt_digest: str | None = None,
) -> dict[str, Any]:
    if private_core_receipt is None or private_core_receipt_digest is None:
        (
            private_core_receipt,
            private_core_receipt_digest,
            _,
        ) = load_private_core_receipt()
    e1_supported = (
        benchmark["rounds"] >= 3 and benchmark["all_result_digests_equal"]
    )
    return {
        "schema_version": "1.0",
        "registry_name": "Stock-Agent public evidence claim registry",
        "current_max_supported_level": "E1" if e1_supported else None,
        "live_e2e_pass": False,
        "evidence_boundary": DISCLAIMER,
        "evidence_tracks": [
            {
                "track_id": "public-offline-replay",
                "evidence_mode": "public synthetic offline replay",
                "source_visibility": "public",
                "publicly_reproducible": True,
                "scope": "Eight-item synthetic fixture and generated artifacts.",
                "must_not_be_interpreted_as": "private canonical Stock-Agent run",
            },
            {
                "track_id": "private-core-receipt",
                "evidence_mode": private_core_receipt["evidence_mode"],
                "source_visibility": "private",
                "publicly_reproducible": False,
                "source_commit": private_core_receipt["source_commit"],
                "receipt_payload_sha256": private_core_receipt_digest,
                "boundaries": private_core_receipt["boundaries"],
                "scope": (
                    "Integrity-checked maintainer receipt for offline "
                    "private-core checks."
                ),
                "must_not_be_interpreted_as": (
                    "publicly reproducible replay or live run"
                ),
            },
        ],
        "claims": [
            {
                "claim_id": "E1-OFFLINE-REPLAY",
                "level": "E1",
                "status": "supported" if e1_supported else "not_verified",
                "statement": (
                    "An integrity-checked eight-item synthetic fixture produces "
                    "the same semantic result digest across at least three "
                    "local offline replay rounds."
                ),
                "evidence": [
                    "output/run_receipt.json",
                    "output/benchmark.json",
                    "output/report.md",
                    "tests/test_replay.py",
                ],
                "limitations": [
                    "Supports only the public offline replay package.",
                    "Does not validate the private or canonical Stock-Agent runtime.",
                ],
            },
            {
                "claim_id": "E1-PRIVATE-CORE-FROZEN-RECEIPT",
                "level": "E1",
                "status": "supported_receipt_only",
                "evidence_track": "private-core-receipt",
                "claim_type": "private_source_receipt_only",
                "publicly_reproducible": False,
                "source_commit": private_core_receipt["source_commit"],
                "verified_on": private_core_receipt["verified_on"],
                "verification_environment": private_core_receipt[
                    "verification_environment"
                ],
                "commands": private_core_receipt["commands"],
                "statement": (
                    "An integrity-checked maintainer receipt bound to the frozen "
                    "private commit records bounded offline fixture checks."
                ),
                "verification_receipts": private_core_receipt[
                    "verification_receipts"
                ],
                "boundaries": private_core_receipt["boundaries"],
                "evidence": [
                    {
                        "type": "integrity_checked_private_source_receipt",
                        "path": (
                            "stock_agent_evidence/receipts/"
                            f"{PRIVATE_CORE_RECEIPT}.json"
                        ),
                        "payload_sha256": private_core_receipt_digest,
                    }
                ],
                "limitations": private_core_receipt["limitations"],
            },
            {
                "claim_id": "E2-LIVE-PROVIDER-CANARY",
                "level": "E2",
                "status": "not_verified",
                "statement": "No live provider canary is included.",
                "evidence": [],
                "required_next": "Timestamped real-provider canary with bounded scope.",
            },
            {
                "claim_id": "E3-INDEPENDENT-OPERATOR",
                "level": "E3",
                "status": "not_verified",
                "statement": "No independent reviewer or second-operator run is claimed.",
                "evidence": [],
                "required_next": "Independent install, replay, and signed run receipt.",
            },
            {
                "claim_id": "E4-REAL-USER-OUTCOME",
                "level": "E4",
                "status": "not_verified",
                "statement": "No real-user reuse, adoption, or outcome is claimed.",
                "evidence": [],
                "required_next": "Repeated real-user pilot with measured outcomes.",
            },
        ],
        "prohibited_inferences": [
            "production deployment",
            "customer acceptance",
            "user adoption",
            "investment return",
            "speedup versus an uncontrolled historical workload",
        ],
    }


def build_receipt(
    result: dict[str, Any],
    source_label: str,
    report: str,
    claims: dict[str, Any],
    benchmark: dict[str, Any],
) -> dict[str, Any]:
    claims_text = json.dumps(claims, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    return {
        "schema_version": "1.0",
        "run_id": f"offline-{result['result_sha256'][:16]}",
        "evidence_track": "public-offline-replay",
        "mode": MODE,
        "disclaimer": DISCLAIMER,
        "scope_separation": {
            "this_receipt_covers": "public synthetic offline replay only",
            "private_core_receipt_is_part_of_this_run": False,
            "private_core_receipt_location": "output/claims.json",
        },
        "fixture": {
            "id": result["fixture_id"],
            "source": source_label,
            "payload_sha256": result["fixture_payload_sha256"],
            "integrity_pass": True,
        },
        "configuration": result["configuration"],
        "logical_as_of": result["logical_as_of"],
        "result_sha256": result["result_sha256"],
        "summary": result["summary"],
        "checks": {
            "deterministic_result_digest_pass": benchmark[
                "all_result_digests_equal"
            ],
            "minimum_three_rounds_pass": benchmark["rounds"] >= 3,
            "live_e2e_pass": False,
        },
        "artifacts": {
            "report.md": {"sha256": _sha256_text(report)},
            "claims.json": {"sha256": _sha256_text(claims_text)},
            "benchmark.json": {
                "sha256": None,
                "note": "Excluded because local wall-clock timings vary by machine.",
            },
        },
        "claim_level": "E1",
        "unverified_levels": ["E2", "E3", "E4"],
    }


def _write_json(path: Path, value: dict[str, Any]) -> None:
    path.write_text(
        json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )


def build_bundle(
    fixture_spec: str,
    output_dir: Path,
    rounds: int = 3,
    injection: str | None = None,
) -> dict[str, Any]:
    fixture, fixture_digest, source_label = load_fixture(fixture_spec)
    (
        private_core_receipt,
        private_core_receipt_digest,
        _,
    ) = load_private_core_receipt()
    result = replay_fixture(fixture, fixture_digest, injection)
    report = render_report(result)
    benchmark = run_benchmark(
        fixture=fixture,
        fixture_digest=fixture_digest,
        rounds=rounds,
        injection=injection,
    )
    claims = build_claims(
        result,
        benchmark,
        private_core_receipt,
        private_core_receipt_digest,
    )
    receipt = build_receipt(result, source_label, report, claims, benchmark)

    output_dir.mkdir(parents=True, exist_ok=True)
    _write_json(output_dir / "run_receipt.json", receipt)
    _write_json(output_dir / "benchmark.json", benchmark)
    (output_dir / "report.md").write_text(report, encoding="utf-8")
    _write_json(output_dir / "claims.json", claims)
    return {
        "output_dir": str(output_dir.resolve()),
        "fixture": result["fixture_id"],
        "result_sha256": result["result_sha256"],
        "synthetic_items": result["summary"]["synthetic_items"],
        "pass_research_only": result["summary"]["pass_research_only"],
        "fail_closed": result["summary"]["fail_closed"],
        "benchmark_rounds": rounds,
        "live_e2e_pass": False,
    }
