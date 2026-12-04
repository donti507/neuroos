"""NeuroBudget computational economics, enforcement, and proxy-reliability policy (Phase 5J Track I)."""

from __future__ import annotations

from typing import Any

from neuroos.compute.models import BudgetConstraint, ResourceRequirements
from neuroos.compute.store import PersistentComputeStore


class NeuroBudgetEngine:
    """Enforces CPU-hour, GPU-hour, wall-clock, memory, and optional verified-pricing budgets."""

    def __init__(self, store: PersistentComputeStore, constraint: BudgetConstraint | None = None) -> None:
        self.store = store
        self.constraint = constraint or BudgetConstraint()

    def check_admission(
        self,
        req: ResourceRequirements,
        *,
        active_jobs: int = 0,
        unit_price_per_hour_usd: float | None = None,
    ) -> dict[str, Any]:
        totals = self.store.get_budget_totals()
        est_hours = req.estimated_runtime_s / 3600.0
        projected_cpu = totals["cpu_hours"] + (0.0 if req.requires_gpu else est_hours * req.cpu_cores)
        projected_gpu = totals["gpu_hours"] + (est_hours if req.requires_gpu else 0.0)
        projected_wall = totals["wall_clock_s"] + req.estimated_runtime_s

        if active_jobs >= self.constraint.max_concurrent_jobs:
            raise PermissionError(f"Concurrency limit reached ({active_jobs}/{self.constraint.max_concurrent_jobs}).")
        if req.ram_mb > self.constraint.max_memory_mb:
            raise PermissionError(f"Requested RAM {req.ram_mb} MB exceeds budget max {self.constraint.max_memory_mb} MB.")
        if projected_cpu > self.constraint.max_cpu_hours:
            raise PermissionError(f"Projected CPU-hours {projected_cpu:.4f} exceeds budget {self.constraint.max_cpu_hours}.")
        if projected_gpu > self.constraint.max_gpu_hours:
            raise PermissionError(f"Projected GPU-hours {projected_gpu:.4f} exceeds budget {self.constraint.max_gpu_hours}.")
        if projected_wall > self.constraint.max_wall_clock_s:
            raise PermissionError(f"Projected wall clock {projected_wall:.1f}s exceeds budget {self.constraint.max_wall_clock_s}s.")

        est_cost = None
        if unit_price_per_hour_usd is not None:
            est_cost = round(est_hours * unit_price_per_hour_usd, 6)
            if self.constraint.max_cost_usd is not None and est_cost > self.constraint.max_cost_usd:
                raise PermissionError(f"Estimated cost ${est_cost:.4f} exceeds max_cost_usd=${self.constraint.max_cost_usd:.4f}.")

        return {
            "admitted": True,
            "projected_cpu_hours": round(projected_cpu, 6),
            "projected_gpu_hours": round(projected_gpu, 6),
            "estimated_cost_usd": est_cost,
        }

    def utilization_report(self, *, unit_price_per_hour_usd: float | None = None) -> dict[str, Any]:
        totals = self.store.get_budget_totals()
        cost = None
        if unit_price_per_hour_usd is not None:
            cost = round((totals["cpu_hours"] + totals["gpu_hours"]) * unit_price_per_hour_usd, 6)
        return {
            "used": totals,
            "limits": self.constraint.model_dump(),
            "cpu_utilization_pct": round(100.0 * totals["cpu_hours"] / max(1e-9, self.constraint.max_cpu_hours), 3),
            "gpu_utilization_pct": round(100.0 * totals["gpu_hours"] / max(1e-9, self.constraint.max_gpu_hours), 3) if self.constraint.max_gpu_hours > 0 else 0.0,
            "verified_cost_usd": cost,
        }

    @staticmethod
    def evaluate_proxy_budget_policy(low_vs_high_spearman: float) -> dict[str, Any]:
        """Integrate Phase 5I proxy-rejection safeguard with budget allocation."""
        reliable = low_vs_high_spearman >= 0.5
        return {
            "proxy_reliable": reliable,
            "spearman_r": round(float(low_vs_high_spearman), 4),
            "allocation_strategy": "MULTI_FIDELITY_WARM_START" if reliable else "DIRECT_HIGH_FIDELITY_WITHIN_BUDGET",
            "reason": (
                "Low-fidelity proxy rank correlation is acceptable."
                if reliable
                else "Low-fidelity proxy unreliable (Spearman < 0.5); reallocating budget to direct high-fidelity runs."
            ),
        }
