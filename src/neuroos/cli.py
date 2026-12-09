"""NeuroOS command-line interface."""

from __future__ import annotations

import argparse
import subprocess
from pathlib import Path
from typing import Sequence

from neuroos.core.fetch_circuit import NEUPRINT_DEFAULT_SERVER, fetch_circuit
from neuroos.report import compare_circuits, export_demo, robustness_report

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
    rep.add_argument("--pdf", action="store_true", help="Also write citable report.pdf next to report.html")

    cmp_p = subparsers.add_parser(
        "compare",
        help="Compare a user-supplied circuit between two connectomes",
    )
    cmp_p.add_argument("--a", required=True, type=Path, help="Edges CSV/Parquet for connectome A")
    cmp_p.add_argument("--b", required=True, type=Path, help="Edges CSV/Parquet for connectome B")
    cmp_p.add_argument("--neurons-a", type=Path, default=None, help="Optional neurons CSV/Parquet for A")
    cmp_p.add_argument("--neurons-b", type=Path, default=None, help="Optional neurons CSV/Parquet for B")
    cmp_p.add_argument("--map", dest="map_path", type=Path, default=None, help="Optional neuron map.csv")
    cmp_p.add_argument(
        "--match-by",
        choices=["auto", "id", "type_instance"],
        default="auto",
        help="Neuron matching strategy when --map is omitted (default: auto)",
    )
    cmp_p.add_argument("--out", required=True, type=Path, help="Output directory for report.json and report.html")
    cmp_p.add_argument("--pdf", action="store_true", help="Also write citable report.pdf next to report.html")

    fc = subparsers.add_parser(
        "fetch-circuit",
        help="Fetch a subcircuit from neuPrint or a local FlyWire feather/csv file",
    )
    fc.add_argument("--source", required=True, choices=["neuprint", "flywire-file"], help="Circuit source")
    fc.add_argument("--dataset", default=None, help="neuPrint dataset (e.g. male-cns:v1.0, hemibrain:v1.2.1, manc)")
    fc.add_argument("--types", default=None, help='Neuron type regex pattern (e.g. "MBON.*")')
    fc.add_argument("--file", dest="file_path", type=Path, default=None, help="Path to FlyWire v783 feather/csv file")
    fc.add_argument("--server", default=NEUPRINT_DEFAULT_SERVER, help="neuPrint server hostname")
    fc.add_argument("--out", required=True, type=Path, help="Output directory for edges.csv and neurons.csv")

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

    pt = subparsers.add_parser(
        "perturb",
        help="Apply a connectome-error perturbation model to a circuit directory",
    )
    pt.add_argument("--circuit", required=True, type=Path, help="Input circuit directory (edges.csv + optional neurons.csv)")
    pt.add_argument(
        "--model",
        required=True,
        choices=[
            "version_swap",
            "synapse_threshold",
            "edge_dropout",
            "false_edges",
            "weight_noise",
            "missing_neurons",
            "cross_fly_swap",
        ],
        help="Perturbation model name",
    )
    pt.add_argument("--p", type=float, default=None, help="Probability parameter (edge_dropout, false_edges)")
    pt.add_argument("--k", type=float, default=None, help="Minimum synapse weight (synapse_threshold)")
    pt.add_argument("--sigma", type=float, default=None, help="Lognormal noise sigma (weight_noise)")
    pt.add_argument("--frac", type=float, default=None, help="Fraction of neurons to drop (missing_neurons)")
    pt.add_argument("--types", nargs="*", default=None, help="Optional neuron types filter (missing_neurons)")
    pt.add_argument("--seed", type=int, default=0, help="Random seed (default: 0)")
    pt.add_argument("--target", type=Path, default=None, help="Target circuit directory (version_swap, cross_fly_swap)")
    pt.add_argument("--map", dest="map_path", type=Path, default=None, help="Optional mapping CSV (version_swap, cross_fly_swap)")
    pt.add_argument("--weight", type=float, default=1.0, help="Added edge weight (false_edges, default: 1.0)")
    pt.add_argument("--out", required=True, type=Path, help="Output directory for perturbed circuit and report")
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
            pdf=args.pdf,
        )
        print(f"Report written to {args.out}")
        return 0
    if args.command == "compare":
        compare_circuits(
            args.a,
            args.b,
            neurons_a=args.neurons_a,
            neurons_b=args.neurons_b,
            map_path=args.map_path,
            match_by=args.match_by,
            out_dir=args.out,
            pdf=args.pdf,
        )
        print(f"Comparison report written to {args.out}")
        return 0
    if args.command == "fetch-circuit":
        meta = fetch_circuit(
            source=args.source,
            out_dir=args.out,
            dataset=args.dataset,
            types=args.types,
            file_path=args.file_path,
            server=args.server,
        )
        print(f"Circuit fetched ({meta['n_neurons']} neurons, {meta['n_edges']} edges) to {args.out}")
        return 0
    if args.command == "fetch-data":
        ref_dir = fetch_data(args.dest, commit=args.commit)
        print(f"References fetched to {ref_dir}")
        return 0
    if args.command == "demo-export":
        export_demo(args.out, references_dir=args.references_dir)
        print(f"Demo exported to {args.out}")
        return 0
    if args.command == "perturb":
        from neuroos.perturb import run_perturb

        run_perturb(
            circuit_dir=args.circuit,
            model=args.model,
            out_dir=args.out,
            p=args.p,
            k=args.k,
            sigma=args.sigma,
            frac=args.frac,
            seed=args.seed,
            types=args.types,
            target_dir=args.target,
            map_path=args.map_path,
            weight=args.weight,
        )
        print(f"Perturbed circuit and report written to {args.out}")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
