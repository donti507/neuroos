"""NeuroOS Phase 5H Scientific Intelligence & Autonomous Research Laboratory."""

from neuroos.ai.assistant import NeuroAIAssistant
from neuroos.ai.auto_experiment import build_experiment_plan, execute_experiment_plan
from neuroos.ai.evidence import evaluate_scientific_reliability, holm_bonferroni
from neuroos.ai.hypothesis import generate_and_rank_hypotheses
from neuroos.ai.knowledge import ScientificKnowledgeBase
from neuroos.ai.neurodiscover import discover_circuit_structure
from neuroos.ai.neurofit import fit_lif_to_synthetic_ground_truth
from neuroos.ai.neurooptimizer import run_budget_optimization
from neuroos.ai.scheduler import benchmark_cpu_vs_gpu_repeated, recommend_compute_device
from neuroos.ai.security import RestrictedToolRegistry, sanitize_untrusted_text

__all__ = [
    "NeuroAIAssistant",
    "RestrictedToolRegistry",
    "ScientificKnowledgeBase",
    "benchmark_cpu_vs_gpu_repeated",
    "build_experiment_plan",
    "discover_circuit_structure",
    "evaluate_scientific_reliability",
    "execute_experiment_plan",
    "fit_lif_to_synthetic_ground_truth",
    "generate_and_rank_hypotheses",
    "holm_bonferroni",
    "recommend_compute_device",
    "run_budget_optimization",
    "sanitize_untrusted_text",
]
