from __future__ import annotations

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
    build_claims,
    build_receipt,
    load_fixture,
    render_report,
    replay_fixture,
    run_benchmark,
)


class EvidenceReplayTests(unittest.TestCase):
    def setUp(self) -> None:
        self.fixture, self.digest, self.source = load_fixture("research-pack-v1")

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


if __name__ == "__main__":
    unittest.main()
