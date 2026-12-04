"""Track D: AutoExperiment DAG planner, budget enforcement, human approval gate, and execution."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from neuroos.ai.evidence import evaluate_scientific_reliability
from neuroos.ai.security import RestrictedToolRegistry


def build_experiment_plan(
    *,
    goal: str,
    dataset_version: str = "fafb",
    target_prefix: str = "Delta7",
    n_seeds: int = 2,
    max_budget_runs: int = 8,
) -> dict[str, Any]:
    """Construct a dependency-ordered experiment DAG within computational budget."""
    if n_seeds < 1 or n_seeds > 5:
        raise ValueError("n_seeds must be between 1 and 5")
    estimated_runs = 1 + n_seeds + 1
    if estimated_runs > max_budget_runs:
        raise ValueError(f"Plan requires {estimated_runs} runs, exceeding max_budget_runs={max_budget_runs}")

    plan_id = uuid.uuid4().hex[:10]
    nodes = [
        {
            "step_id": "baseline_twin",
            "tool": "run_twin",
            "depends_on": [],
            "params": {"version": dataset_version, "steps": 40, "n_headings": 16, "seed": 0},
            "estimated_cost": "low",
        },
        {
            "step_id": "biophys_baseline",
            "tool": "biophys_simulate",
            "depends_on": ["baseline_twin"],
            "params": {"dataset_version": dataset_version, "model_type": "lif", "duration_ms": 50.0, "seed": 0},
            "estimated_cost": "low",
        },
        {
            "step_id": "causal_intervention",
            "tool": "run_causal",
            "depends_on": ["baseline_twin"],
            "params": {"version": dataset_version, "target_prefix": target_prefix, "n_headings": 16, "n_random_controls": 1},
            "estimated_cost": "medium",
        },
    ]
    return {
        "plan_id": plan_id,
        "goal": goal,
        "dataset_version": dataset_version,
        "estimated_runs": estimated_runs,
        "max_budget_runs": max_budget_runs,
        "requires_human_approval": True,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "nodes": nodes,
    }


def execute_experiment_plan(
    plan: dict[str, Any],
    registry: RestrictedToolRegistry,
    *,
    approved: bool = False,
) -> dict[str, Any]:
    """Execute a validated experiment DAG only after explicit human approval."""
    if not approved:
        return {
            "status": "awaiting_approval",
            "plan_id": plan["plan_id"],
            "message": "Inspect the planned nodes and budget, then re-submit with approved=true.",
            "plan": plan,
        }

    results: dict[str, Any] = {}
    for node in plan["nodes"]:
        out = registry.execute(node["tool"], node["params"], approved=True)
        results[node["step_id"]] = out["result"]

    causal = results.get("causal_intervention", {})
    reliability = evaluate_scientific_reliability(
        claim=f"In-silico {plan.get('goal', 'intervention')} on {plan['dataset_version']}",
        epistemic_tag="IN_SILICO_CAUSAL",
        n_seeds=1,
        has_negative_control=causal.get("random_control_error_40_mean") is not None,
        cross_reconstruction_tested=False,
    )
    return {
        "status": "completed",
        "plan_id": plan["plan_id"],
        "results": results,
        "reliability_audit": reliability,
    }
