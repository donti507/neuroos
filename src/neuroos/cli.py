"""NeuroOS command-line interface."""

from __future__ import annotations

import argparse
import subprocess
from pathlib import Path
from typing import Sequence

from neuroos.report import export_demo, robustness_report

CHESSFLY_REPO_URL = "https://github.com/donti507/chessfly.git"
CHESSFLY_PINNED_COMMIT = "c33db9f6fe3d672c89af2d3ddad84c3dc15b976e"
DEFAULT_FETCH_DEST = Path.home() / ".neuroos" / "references"


def fetch_data(
    dest: Path | str | None = None,
    *,
    commit: str = CHESSFLY_PINNED_COMMIT,
    repo_url: str = CHESSFLY_REPO_URL,
) -> Path:
    """Clone donti507/chessfly at the pinned commit into ~/.neuroos/references/chessfly."""
    ref_dir = Path(dest).expanduser() if dest is not None else DEFAULT_FETCH_DEST
    chessfly_dir = ref_dir / "chessfly"
    ref_dir.mkdir(parents=True, exist_ok=True)
    if not (chessfly_dir / ".git").exists():
        subprocess.run(["git", "init", str(chessfly_dir)], check=True)
        subprocess.run(
            ["git", "-C", str(chessfly_dir), "remote", "add", "origin", repo_url],
            check=True,
        )
    subprocess.run(
        ["git", "-C", str(chessfly_dir), "fetch", "--depth", "1", "origin", commit],
        check=True,
    )
    subprocess.run(
        ["git", "-c", "advice.detachedHead=false", "-C", str(chessfly_dir), "checkout", "FETCH_HEAD"],
        check=True,
    )
    return ref_dir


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

    fetch = subparsers.add_parser(
        "fetch-data",
        help="Clone pinned donti507/chessfly reference data into ~/.neuroos/references",
    )
    fetch.add_argument(
        "--dest",
        type=Path,
        default=DEFAULT_FETCH_DEST,
        help="Destination references directory (default: ~/.neuroos/references)",
    )
    fetch.add_argument(
        "--commit",
        default=CHESSFLY_PINNED_COMMIT,
        help=f"Pinned chessfly commit (default: {CHESSFLY_PINNED_COMMIT[:7]})",
    )

    demo = subparsers.add_parser(
        "demo-export",
        help="Export A/B/C demo JSON bundles and manifest.json",
    )
    demo.add_argument("--out", required=True, type=Path, help="Output directory for demo bundle")
    demo.add_argument(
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
    if args.command == "fetch-data":
        ref_dir = fetch_data(args.dest, commit=args.commit)
        print(f"References fetched to {ref_dir}")
        return 0
    if args.command == "demo-export":
        export_demo(args.out, references_dir=args.references_dir)
        print(f"Demo exported to {args.out}")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
