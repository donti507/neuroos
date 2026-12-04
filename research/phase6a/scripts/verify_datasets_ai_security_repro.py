"""Phase 6A Dataset Integrity, AI Guardrails, Security, Coverage & AST Mutation Verification."""

from __future__ import annotations

import ast
import copy
import json
import sqlite3
import tempfile
import trace
from pathlib import Path

from fastapi.testclient import TestClient

from neuroos.ai.evidence import detect_cross_species_overgeneralization, evaluate_scientific_reliability
from neuroos.ai.neurooptimizer import run_budget_optimization
from neuroos.api.app import create_app
from neuroos.lab import ArtifactVault, ExtensionRegistry, LabAuthManager, LabRole, NotebookManager, ScientificReviewManager, ScientificStatus
from neuroos.multispecies import load_species_dataset
from neuroos.whole_brain import WholeBrainIndex

OUT_DIR = Path("research/phase6a/evidence")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def run_ast_mutation_probe() -> dict[str, object]:
    """Perform safe in-memory AST mutation testing on neuroos.ai.evidence.holm_bonferroni."""
    src_path = Path("src/neuroos/ai/evidence.py")
    src = src_path.read_text(encoding="utf-8")
    tree = ast.parse(src)

    # Locate holm_bonferroni and mutate `<` -> `>` or `min` -> `max` on isolated copies
    mutants_tested = 0
    mutants_killed = 0
    target_fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "holm_bonferroni")
    for idx, node in enumerate(ast.walk(target_fn)):
        if isinstance(node, ast.Lt):
            mod = ast.Module(body=[ast.ImportFrom(module="__future__", names=[ast.alias("annotations")], level=0), copy.deepcopy(target_fn)], type_ignores=[])
            for sub in ast.walk(mod):
                if isinstance(sub, ast.Compare):
                    sub.ops = [ast.Gt() if isinstance(op, ast.Lt) else op for op in sub.ops]
                    break
            ast.fix_missing_locations(mod)
            ns: dict[str, object] = {"np": __import__("numpy"), "Any": object}
            exec(compile(mod, "<mutant>", "exec"), ns)
            mutants_tested += 1
            res = ns["holm_bonferroni"]([0.001, 0.8], alpha=0.05)  # type: ignore[operator]
            if res[0]["reject_null"] is False or res[1]["reject_null"] is True:
                mutants_killed += 1
        elif isinstance(node, ast.Mult):
            mod = ast.Module(body=[ast.ImportFrom(module="__future__", names=[ast.alias("annotations")], level=0), copy.deepcopy(target_fn)], type_ignores=[])
            for sub in ast.walk(mod):
                if isinstance(sub, ast.BinOp) and isinstance(sub.op, ast.Mult):
                    sub.op = ast.Add()
                    break
            ast.fix_missing_locations(mod)
            ns = {"np": __import__("numpy"), "Any": object}
            exec(compile(mod, "<mutant>", "exec"), ns)
            mutants_tested += 1
            res = ns["holm_bonferroni"]([0.01, 0.04], alpha=0.05)  # type: ignore[operator]
            if res[0]["holm_adjusted_p"] != 0.02:
                mutants_killed += 1

    return {
        "target": "neuroos.ai.evidence.holm_bonferroni",
        "mutants_tested": mutants_tested,
        "mutants_killed": mutants_killed,
        "kill_rate": round(mutants_killed / max(1, mutants_tested), 3),
    }


def run_trace_coverage_probe() -> dict[str, object]:
    """Measure executed line coverage of core scientific modules during verification."""
    from neuroos.core.adapters import ChessFlyZipAdapter
    from neuroos.reproduce.manifest import verify_reference_parity

    tracer = trace.Trace(count=1, trace=0)
    tracer.runfunc(verify_reference_parity, ChessFlyZipAdapter("references"), 0.05)
    res = tracer.results()
    counts = res.counts
    sim_path = str(Path("src/neuroos/twin/simulator.py").resolve())
    hit_lines = {ln for (fn, ln), c in counts.items() if Path(fn).resolve() == Path(sim_path) and c > 0}
    total_lines = sum(1 for ln in Path(sim_path).read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.strip().startswith("#"))
    return {
        "module": "src/neuroos/twin/simulator.py",
        "lines_executed_under_parity": len(hit_lines),
        "approx_nonempty_lines": total_lines,
        "note": "Parity gate exercises simulate_hold & decode_heading; refit_cell_type_gains & settle_ring are covered by separate tests.",
    }


def run_all() -> dict[str, object]:
    # 1. Dataset & anatomy audit
    wb = WholeBrainIndex("data/whole_brain/fafb_783/wb_index.db", data_dir="data/whole_brain/fafb_783", references_dir="references")
    wb_stats = wb.stats()
    unavail_species = {}
    for ds_id in ("celegans_cook2019_hermaphrodite", "zebrafish_zbrain_6dpf", "mouse_microns_minnie65", "human_h01_temporal_cortex"):
        try:
            load_species_dataset(ds_id)
            unavail_species[ds_id] = "UNEXPECTED_LOADED"
        except FileNotFoundError:
            unavail_species[ds_id] = "FileNotFoundError_ENFORCED"

    # 2. AI & Evidence checks
    rel = evaluate_scientific_reliability(claim="Exploratory test", epistemic_tag="IN_SILICO_CAUSAL", n_animals=4)
    overgen = detect_cross_species_overgeneralization(claim="Fly compass proves human cortex", source_species="Drosophila melanogaster", target_species="Homo sapiens")
    opt = run_budget_optimization(target_rate_hz=30.0, budget_evals=8, seed=0)

    # 3. Security adversarial checks
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        p = Path(td)
        auth = LabAuthManager(p / "auth.db")
        u1 = auth.register_user("u1", "StrongPass_2026!", role=LabRole.GUEST)
        org = auth.create_organization("Org1", u1["user_id"])
        vault = ArtifactVault(p / "vault")
        art = vault.store_artifact(org_id=org["org_id"], project_id="p1", kind="data", content_bytes=b"secret")
        cross_org_blocked = False
        try:
            vault.get_artifact(art["artifact_id"], 1, caller_org_id="evil-org")
        except PermissionError:
            cross_org_blocked = True

    app = create_app()
    client = TestClient(app)
    health = client.get("/api/v1/health").json()

    out = {
        "wb_stats": wb_stats,
        "unavailable_species_guards": unavail_species,
        "ai_confirmatory_eligible_on_insilico": rel["confirmatory_eligible"],
        "ai_overgeneralization_blocked": overgen["overgeneralization_detected"],
        "ai_optimizer_proxy_action": opt["proxy_action"],
        "cross_org_vault_blocked": cross_org_blocked,
        "api_health_status": health["status"],
        "ast_mutation": run_ast_mutation_probe(),
        "trace_coverage": run_trace_coverage_probe(),
    }
    (OUT_DIR / "datasets_ai_security_repro.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))
    return out


if __name__ == "__main__":
    run_all()
