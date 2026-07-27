from __future__ import annotations

import hashlib
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from stock_agent_evidence.__main__ import main
from stock_agent_evidence.replay import (
    EvidenceError,
    FixtureIntegrityError,
    ReceiptIntegrityError,
    build_claims,
    build_receipt,
    load_fixture,
    load_private_core_receipt,
    render_report,
    replay_fixture,
    run_benchmark,
)


class EvidenceReplayTests(unittest.TestCase):
    def setUp(self) -> None:
        self.fixture, self.digest, self.source = load_fixture("research-pack-v1")
        (
            self.private_receipt,
            self.private_receipt_digest,
            self.private_receipt_source,
        ) = load_private_core_receipt()

    def test_fixture_is_integrity_checked_and_contains_eight_synthetic_items(self):
        self.assertEqual(8, len(self.fixture["items"]))
        self.assertTrue(self.fixture["metadata"]["synthetic"])
        self.assertEqual("synthetic_offline_replay", self.fixture["metadata"]["mode"])
        self.assertEqual(64, len(self.digest))

    def test_replay_and_static_artifacts_are_deterministic(self):
        first = replay_fixture(self.fixture, self.digest)
        second = replay_fixture(self.fixture, self.digest)
        self.assertEqual(first, second)
        self.assertEqual(first["result_sha256"], second["result_sha256"])

        first_report = render_report(first)
        second_report = render_report(second)
        self.assertEqual(first_report, second_report)

        benchmark = run_benchmark(self.fixture, self.digest, 3, None)
        first_claims = build_claims(first, benchmark)
        second_claims = build_claims(second, benchmark)
        self.assertEqual(first_claims, second_claims)
        self.assertEqual(
            build_receipt(first, self.source, first_report, first_claims, benchmark),
            build_receipt(second, self.source, second_report, second_claims, benchmark),
        )

    def test_failure_injection_adds_a_fail_closed_record(self):
        baseline = replay_fixture(self.fixture, self.digest)
        injected = replay_fixture(self.fixture, self.digest, "late-write")
        self.assertEqual(
            baseline["summary"]["fail_closed"] + 1,
            injected["summary"]["fail_closed"],
        )
        self.assertEqual("FAIL_CLOSED", injected["records"][0]["gate_status"])
        self.assertIn("injected_late_write", injected["records"][0]["fail_reasons"])
        self.assertFalse(injected["summary"]["live_e2e_pass"])

    def test_missing_source_injection_fails_closed(self):
        injected = replay_fixture(self.fixture, self.digest, "missing-source")
        self.assertEqual("FAIL_CLOSED", injected["records"][0]["gate_status"])
        self.assertTrue(
            any(
                reason.startswith("missing_required_source:")
                for reason in injected["records"][0]["fail_reasons"]
            )
        )

    def test_tampered_fixture_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "tampered.json"
            tampered = json.loads(
                json.dumps(self.fixture, ensure_ascii=False, sort_keys=True)
            )
            tampered["items"][0]["priority"] = 99
            path.write_text(json.dumps(tampered), encoding="utf-8")
            with self.assertRaises(FixtureIntegrityError):
                load_fixture(str(path))

    def test_private_core_receipt_is_integrity_checked_and_bounded(self):
        self.assertEqual(
            "1233f6fea0f26b9ec0f21e8301b537921e051beb",
            self.private_receipt["source_commit"],
        )
        self.assertEqual("2026-07-28", self.private_receipt["verified_on"])
        self.assertEqual(
            {"python": "3.14.5", "platform": "Darwin arm64"},
            self.private_receipt["verification_environment"],
        )
        self.assertEqual(
            [
                "python3 tests/run_stdlib_test_suite.py --all",
                (
                    "python3 scripts/stress_stock_agent_concurrency.py "
                    "--rounds 3 --roots 3 --max-wall-seconds 180"
                ),
                "python3 scripts/contract_lint.py --json",
            ],
            self.private_receipt["commands"],
        )
        self.assertEqual(
            {
                "private_source_receipt_only": True,
                "offline_fixture_only": True,
                "real_codex_spawn": False,
                "live_e2e_pass": False,
                "goal_complete_pass": False,
            },
            self.private_receipt["boundaries"],
        )
        self.assertEqual(64, len(self.private_receipt_digest))
        verification = self.private_receipt["verification_receipts"]
        self.assertEqual(
            {
                "passed": 64,
                "total": 64,
                "status": "pass",
            },
            verification["stdlib_isolation"],
        )
        self.assertEqual(3, verification["multi_root_stress"]["rounds"])
        self.assertEqual(3, verification["multi_root_stress"]["roots_per_round"])
        self.assertEqual(20260720, verification["multi_root_stress"]["seed"])
        self.assertEqual(
            {
                "workers": 3,
                "nominal_slots": 6,
                "succeeded": 6,
                "pending": 0,
                "all_terminal": True,
                "locks_clean": True,
                "status": "pass",
            },
            verification["slot_lifecycle_race"],
        )
        self.assertEqual(
            {
                "regression_cases": 50,
                "wave_keys": 16,
                "status": "pass",
            },
            verification["contract_lint"],
        )

    def test_tampered_private_core_receipt_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "tampered-receipt.json"
            tampered = json.loads(
                json.dumps(
                    self.private_receipt,
                    ensure_ascii=False,
                    sort_keys=True,
                )
            )
            tampered["verification_receipts"]["stdlib_isolation"]["passed"] = 63
            path.write_text(json.dumps(tampered), encoding="utf-8")
            with self.assertRaises(ReceiptIntegrityError):
                load_private_core_receipt(str(path))

    def test_rehashed_scope_expansion_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "expanded-receipt.json"
            expanded = json.loads(
                json.dumps(
                    self.private_receipt,
                    ensure_ascii=False,
                    sort_keys=True,
                )
            )
            expanded["boundaries"]["real_codex_spawn"] = True
            payload = {
                key: value
                for key, value in expanded.items()
                if key != "integrity"
            }
            canonical = json.dumps(
                payload,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            )
            expanded["integrity"]["payload_sha256"] = hashlib.sha256(
                canonical.encode("utf-8")
            ).hexdigest()
            path.write_text(json.dumps(expanded), encoding="utf-8")
            with self.assertRaises(ReceiptIntegrityError):
                load_private_core_receipt(str(path))

    def test_claims_keep_public_replay_and_private_receipt_separate(self):
        result = replay_fixture(self.fixture, self.digest)
        benchmark = run_benchmark(self.fixture, self.digest, 3, None)
        claims = build_claims(
            result,
            benchmark,
            self.private_receipt,
            self.private_receipt_digest,
        )
        tracks = {track["track_id"]: track for track in claims["evidence_tracks"]}
        self.assertTrue(tracks["public-offline-replay"]["publicly_reproducible"])
        private_track = tracks["private-core-receipt"]
        self.assertFalse(private_track["publicly_reproducible"])
        self.assertEqual(
            "private-source receipt-only",
            private_track["evidence_mode"],
        )

        private_claim = next(
            claim
            for claim in claims["claims"]
            if claim["claim_id"] == "E1-PRIVATE-CORE-FROZEN-RECEIPT"
        )
        self.assertEqual("supported_receipt_only", private_claim["status"])
        self.assertFalse(private_claim["publicly_reproducible"])
        self.assertEqual(
            64,
            private_claim["verification_receipts"]["stdlib_isolation"]["passed"],
        )
        self.assertEqual(
            "39d5ef60310b5213db4b4fce582dd32f2e375e8b5896c00778319989a00acdc7",
            private_claim["verification_receipts"]["multi_root_stress"][
                "schedule_sha256"
            ],
        )

    def test_benchmark_requires_three_rounds_and_keeps_same_digest(self):
        with self.assertRaises(EvidenceError):
            run_benchmark(self.fixture, self.digest, 2, None)
        benchmark = run_benchmark(self.fixture, self.digest, 3, None)
        self.assertEqual(3, benchmark["rounds"])
        self.assertTrue(benchmark["all_result_digests_equal"])
        self.assertFalse(benchmark["comparison_claim_allowed"])

    def test_required_cli_writes_four_artifacts(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "bundle"
            with redirect_stdout(io.StringIO()):
                exit_code = main(
                    [
                        "replay",
                        "--fixture",
                        "research-pack-v1",
                        "--output",
                        str(output),
                    ]
                )
            self.assertEqual(0, exit_code)
            self.assertEqual(
                {
                    "benchmark.json",
                    "claims.json",
                    "report.md",
                    "run_receipt.json",
                },
                {path.name for path in output.iterdir()},
            )
            receipt = json.loads(
                (output / "run_receipt.json").read_text(encoding="utf-8")
            )
            self.assertFalse(receipt["checks"]["live_e2e_pass"])
            self.assertEqual("E1", receipt["claim_level"])
            self.assertFalse(
                receipt["scope_separation"][
                    "private_core_receipt_is_part_of_this_run"
                ]
            )


if __name__ == "__main__":
    unittest.main()
