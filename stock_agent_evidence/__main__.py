"""Command-line entry point for the offline evidence replay."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .replay import EvidenceError, build_bundle


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="stock-agent-evidence",
        description="Replay an integrity-checked synthetic fixture offline.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    replay = subparsers.add_parser("replay", help="Generate an evidence bundle")
    replay.add_argument(
        "--fixture",
        required=True,
        help="Registered fixture name or path to a fixture JSON file",
    )
    replay.add_argument(
        "--output",
        type=Path,
        default=Path("output"),
        help="Output directory (default: output)",
    )
    replay.add_argument(
        "--rounds",
        type=int,
        default=3,
        help="Offline benchmark rounds; must be at least 3",
    )
    replay.add_argument(
        "--inject-failure",
        choices=("late-write", "missing-source"),
        help="Optional deterministic failure injection",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        summary = build_bundle(
            fixture_spec=args.fixture,
            output_dir=args.output,
            rounds=args.rounds,
            injection=args.inject_failure,
        )
    except EvidenceError as exc:
        parser.exit(2, f"error: {exc}\n")

    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

