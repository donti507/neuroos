"""NeuroOS command-line interface."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Sequence

from neuroos.report import robustness_report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="neuroos", description="NeuroOS scientific CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    rep = subparsers.add_parser("report", help="Generate a 4-section robustness report")
    rep.add_argument("--source", required=True, help='Source network id, e.g. "mcns|neuron|0|0.0"')
    rep.add_argument("--target", required=True, help="Target connectome version, e.g. fafb")
    rep.add_argument("--scale", type=float, default=0.02, help="Perturbation scale (default: 0.02)")
    rep.add_argument("--out", required=True, type=Path, help="Output directory for report.json and report.html")
    rep.add_argument(
        "--references-dir",
        type=Path,
        default=None,
        help="Optional path to references/ directory",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "report":
        robustness_report(
            args.source,
            args.target,
            scale=args.scale,
            out_dir=args.out,
            references_dir=args.references_dir,
        )
        print(f"Report written to {args.out}")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
