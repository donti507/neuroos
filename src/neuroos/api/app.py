"""Versioned FastAPI application (/api/v1) for the six NeuroOS computational modules."""

from __future__ import annotations

import json
import os
import uuid
from pathlib import Path
from typing import Any

import numpy as np

from fastapi import APIRouter, FastAPI, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from neuroos.multispecies import (
    SPECIES_SIM_PRESETS,
    analyze_circuit_similarity,
    compare_connectomes,
    compute_network_metrics,
    get_multispecies_capability_matrix,
    list_registered_datasets,
    load_species_dataset,
    run_multispecies_simulation,
)
from neuroos.compute import (
    CLOUD_PROVIDER_TEMPLATES,
    CLUSTER_PROFILES,
    ComputeMonitor,
    JobSpec,
    NeuroBudgetEngine,
    NeuroComputeEngine,
    NeuroScheduler,
    PersistentComputeStore,
    ScientificStorageManager,
    SlurmAdapter,
    run_gpu_batched_simulation,
    run_partitioned_simulation,
)
from neuroos.lab import (
    BUILTIN_PROTOCOL_TEMPLATES,
    ExtensionRegistry,
    LabAuthManager,
    LabRole,
    NotebookManager,
    ProtocolRegistry,
    ScientificReviewManager,
    ScientificStatus,
    execute_workflow_dag,
    run_unified_research_workflow,
)
from neuroos.benchmarks import (
    COMPETITOR_CAPABILITY_MATRIX,
    run_20_step_unified_workflow,
    run_scientific_benchmark_suite,
)
from neuroos.multispecies.acquisition import DATASET_ACQUISITION_MANIFEST
from neuroos.anatomy import (
    get_anatomy_provenance,
    get_ctsk_path,
    get_dataset_coverage,
    get_neuron_metadata,
    get_region_hierarchy,
    list_available_meshes,
    load_anatomy_manifest,
    load_neuropil_mesh,
    parse_ctsk_bundle,
)

from neuroos.api.contracts import NeuroOSBackend, SimulationRequest
from neuroos.api.jobs import JobManager, ResultCache, resolve_device
from neuroos.biophys import SimulationConfig, estimate_simulation_resources, run_biological_simulation
from neuroos.biophys.dynamics import analyze_network_dynamics
from neuroos.biophys.electrophysiology import analyze_electrophysiology, compute_fi_curve, run_voltage_clamp
from neuroos.biophys.environments import run_closed_loop_environment
from neuroos.biophys.perturbations import run_perturbation_experiment
from neuroos.biophys.plasticity import run_plasticity_protocol
from neuroos.importers import SUPPORTED_FORMATS, validate_import_payload
from neuroos.projects import ProjectStore
from neuroos.whole_brain import CircuitDiscoveryEngine, WholeBrainIndex
from neuroos.workflows import run_demonstration, run_parameter_sweep
from neuroos.api.schemas import (
    CausalRequest,
    CausalResponse,
    DatasetDetail,
    DatasetSummary,
    ErrorEnvelope,
    ExperimentRequest,
    ExperimentResponse,
    JobStatusResponse,
    JobSubmitRequest,
    ProofRequest,
    ProofResponse,
    ReproduceResponse,
    TrustRequest,
    TrustResponse,
    TwinRequest,
    TwinResponse,
)
from neuroos.causal.mechanisms import run_silencing_intervention
from neuroos.core.adapters import VERSION_METADATA
from neuroos.core.contracts import EpistemicStatus
from neuroos.reproduce.manifest import ParityError, create_manifest


def _make_provenance(
    module: str,
    status: EpistemicStatus,
    inputs: dict[str, str],
    hyperparameters: dict[str, Any],
    metrics: dict[str, Any],
    repo_root: Path,
) -> dict[str, Any]:
    return create_manifest(
        run_id=f"api_{uuid.uuid4().hex[:12]}",
        module=module,
        epistemic_status=status,
        inputs=inputs,
        seeds={"seed": int(hyperparameters.get("seed", 0))},
        hyperparameters=hyperparameters,
        metrics=metrics,
        repo_root=repo_root,
    ).to_dict()


EXPERIMENTAL_PREFIXES: tuple[str, ...] = (
    "/api/v1/whole-brain/",
    "/api/v1/biophys/",
    "/api/v1/ai/",
    "/api/v1/multispecies/",
    "/api/v1/compute/",
    "/api/v1/lab/",
    "/api/v1/benchmarks/",
)

MODULE_TIERS: dict[str, str] = {
    "NeuroTwin": "CORE",
    "NeuroTrust": "CORE",
    "NeuroProof": "CORE",
    "NeuroExperiment": "CORE",
    "NeuroReproduce": "CORE",
    "NeuroCausal": "CORE",
    "BioLab": "EXPERIMENTAL",
    "ComparativeLab": "EXPERIMENTAL",
    "ComputeLab": "EXPERIMENTAL",
    "LabHub": "EXPERIMENTAL",
    "NeuroAI": "EXPERIMENTAL",
    "NeuroStudio": "EXPERIMENTAL",
    "NeuroVault": "EXPERIMENTAL",
    "NeuroReview": "EXPERIMENTAL",
    "NeuroNotebook": "EXPERIMENTAL",
    "whole-brain explorer": "EXPERIMENTAL",
    "extensions": "EXPERIMENTAL",
}


def is_experimental_enabled() -> bool:
    """Return True when NEUROOS_EXPERIMENTAL is explicitly enabled (default off)."""
    return os.environ.get("NEUROOS_EXPERIMENTAL", "0").strip().lower() in {"1", "true", "yes", "on"}


def create_app(
    references_dir: str | Path = "references",
    cache_dir: str | Path | None = None,
    auth_token: str | None = None,
) -> FastAPI:
    """Create the versioned NeuroOS FastAPI application with OpenAPI docs, caching, and async jobs."""
    from neuroos.ai import (
        NeuroAIAssistant,
        RestrictedToolRegistry,
        ScientificKnowledgeBase,
        benchmark_cpu_vs_gpu_repeated,
        build_experiment_plan,
        discover_circuit_structure,
        evaluate_scientific_reliability,
        execute_experiment_plan,
        fit_lif_to_synthetic_ground_truth,
        generate_and_rank_hypotheses,
        recommend_compute_device,
        run_budget_optimization,
    )
    from neuroos.ai.comparative_ai import run_comparative_ai_query
    from neuroos.ai.neuropredict import train_and_evaluate_predictor

    ref_path = Path(references_dir)
    repo_root = ref_path.parent if ref_path.name == "references" else Path(".")
    store_path = Path(cache_dir) if cache_dir is not None else (repo_root / ".neuroos_cache")
    expected_token = auth_token if auth_token is not None else os.environ.get("NEUROOS_AUTH_TOKEN")

    backend = NeuroOSBackend(ref_path)
    cache = ResultCache(store_path)
    jobs = JobManager(store_path)
    projects = ProjectStore(store_path / "projects.db")
    circuits = CircuitDiscoveryEngine(backend)
    wb_data_dir = repo_root / "data" / "whole_brain" / "fafb_783"
    _wb_holder: list[WholeBrainIndex] = []

    def _get_wb() -> WholeBrainIndex:
        if not _wb_holder:
            _wb_holder.append(WholeBrainIndex(wb_data_dir / "wb_index.db", data_dir=wb_data_dir, references_dir=ref_path))
        return _wb_holder[0]

    app = FastAPI(
        title="NeuroOS Scientific Intelligence API",
        version="0.3.2",
        description=(
            "Versioned REST API across all six NeuroOS computational modules. "
            "Validated parity capabilities and EXPLORATORY / IN_SILICO_CAUSAL capabilities "
            "are explicitly distinguished on every response."
        ),
        openapi_tags=[
            {"name": "Health", "description": "Service health and compute device status"},
            {"name": "Datasets", "description": "Connectome dataset registry and metadata"},
            {"name": "Anatomy", "description": "Anatomical coverage, FBbt regions, CTSK0001 binary geometry, and provenance"},
            {"name": "NeuroTwin", "description": "Circuit simulation and parameter transplant"},
            {"name": "NeuroTrust", "description": "Distance decomposition and exploratory drift predictors"},
            {"name": "NeuroCausal", "description": "In-silico causal ablations (not biological causality)"},
            {"name": "NeuroProof", "description": "Exploratory proofreading prioritization and release diffs"},
            {"name": "NeuroExperiment", "description": "Dependence-aware design and EIG ranking"},
            {"name": "NeuroReproduce", "description": "46-case ConnectomeTwin parity gate"},
            {"name": "Jobs", "description": "Asynchronous experiment execution and persistence"},
        ],
    )

    # Structured scientific error handlers
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://127.0.0.1:5173", "http://localhost:5173", "http://127.0.0.1:4173", "http://localhost:4173"],
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-CTSK-SHA256", "X-CTSK-LOD", "X-CTSK-Segments"],
    )

    @app.middleware("http")
    async def auth_middleware(request: Request, call_next: Any) -> Response:
        if expected_token and request.url.path.startswith("/api/v1/") and request.url.path != "/api/v1/health":
            hdr = request.headers.get("authorization", "")
            if hdr != f"Bearer {expected_token}":
                return JSONResponse(
                    status_code=401,
                    content={"error_code": "UNAUTHORIZED", "message": "Valid Bearer token required in laboratory-server mode"},
                )
        if request.url.path.startswith(EXPERIMENTAL_PREFIXES):
            if not is_experimental_enabled():
                return JSONResponse(
                    status_code=404,
                    content={
                        "error_code": "EXPERIMENTAL_DISABLED",
                        "message": "Experimental module is disabled. Set NEUROOS_EXPERIMENTAL=1 to enable.",
                        "status": "EXPERIMENTAL",
                    },
                )
            response = await call_next(request)
            if 200 <= response.status_code < 300 and "application/json" in response.headers.get("content-type", ""):
                body = b""
                async for chunk in response.body_iterator:
                    body += chunk
                try:
                    payload = json.loads(body.decode("utf-8"))
                except Exception:
                    return Response(content=body, status_code=response.status_code, media_type=response.media_type)
                if isinstance(payload, dict):
                    payload.setdefault("status", "EXPERIMENTAL")
                    payload["experimental_status"] = "EXPERIMENTAL"
                    payload["epistemic_status"] = "EXPERIMENTAL"
                    return JSONResponse(status_code=response.status_code, content=payload)
                if isinstance(payload, list):
                    tagged = [
                        {
                            **item,
                            "status": item.get("status", "EXPERIMENTAL"),
                            "experimental_status": "EXPERIMENTAL",
                            "epistemic_status": "EXPERIMENTAL",
                        }
                        if isinstance(item, dict)
                        else item
                        for item in payload
                    ]
                    return JSONResponse(status_code=response.status_code, content=tagged)
                return Response(content=body, status_code=response.status_code, media_type="application/json")
            return response
        return await call_next(request)

    @app.exception_handler(PermissionError)
    async def _perm_err(_: Request, exc: PermissionError) -> JSONResponse:
        return JSONResponse(
            status_code=403,
            content=ErrorEnvelope(error_code="FORBIDDEN", message=str(exc)).model_dump(),
        )

    @app.exception_handler(ParityError)
    async def _parity_err(_: Request, exc: ParityError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content=ErrorEnvelope(error_code="PARITY_FAILURE", message=str(exc)).model_dump(),
        )

    @app.exception_handler(ValueError)
    async def _val_err(_: Request, exc: ValueError) -> JSONResponse:
        return JSONResponse(
            status_code=400,
            content=ErrorEnvelope(error_code="INVALID_PARAMETER", message=str(exc)).model_dump(),
        )

    @app.exception_handler(KeyError)
    async def _key_err(_: Request, exc: KeyError) -> JSONResponse:
        return JSONResponse(
            status_code=404,
            content=ErrorEnvelope(error_code="RESOURCE_NOT_FOUND", message=str(exc)).model_dump(),
        )

    @app.exception_handler(FileNotFoundError)
    async def _fnf_err(_: Request, exc: FileNotFoundError) -> JSONResponse:
        return JSONResponse(
            status_code=404,
            content=ErrorEnvelope(error_code="DATASET_FILE_MISSING", message=str(exc)).model_dump(),
        )

    @app.exception_handler(NotImplementedError)
    async def _nie_err(_: Request, exc: NotImplementedError) -> JSONResponse:
        return JSONResponse(
            status_code=501,
            content=ErrorEnvelope(
                error_code="NOT_IMPLEMENTED",
                message=str(exc),
                epistemic_note="External live adapter or unimplemented scientific capability.",
            ).model_dump(),
        )

    v1 = APIRouter(prefix="/api/v1")

    @v1.get("/health", tags=["Health"])
    def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "api_version": "v1",
            "default_device": resolve_device("auto"),
            "experimental_enabled": is_experimental_enabled(),
            "module_tiers": MODULE_TIERS,
        }

    @v1.get("/datasets", response_model=list[DatasetSummary], tags=["Datasets"])
    def list_datasets() -> list[DatasetSummary]:
        out: list[DatasetSummary] = []
        for ver in sorted(VERSION_METADATA):
            g = backend._load_graph(ver)
            out.append(
                DatasetSummary(
                    version=g.version,
                    fly_id=g.fly_id,
                    pipeline=g.pipeline,
                    detector=g.detector,
                    threshold=g.threshold,
                    release=g.release,
                    n_neurons=g.n_neurons,
                    n_edges=g.n_edges,
                    total_synapses=int(g.adjacency.sum()),
                    checksum=g.checksum,
                )
            )
        return out

    @v1.get("/datasets/{version}", response_model=DatasetDetail, tags=["Datasets"])
    def get_dataset(version: str) -> DatasetDetail:
        g = backend._load_graph(version)
        masks = g.family_masks()
        return DatasetDetail(
            version=g.version,
            fly_id=g.fly_id,
            pipeline=g.pipeline,
            detector=g.detector,
            threshold=g.threshold,
            release=g.release,
            n_neurons=g.n_neurons,
            n_edges=g.n_edges,
            total_synapses=int(g.adjacency.sum()),
            checksum=g.checksum,
            family_counts={k: int(v.sum()) for k, v in masks.items()},
        )

    def _exec_twin(req: TwinRequest) -> tuple[dict[str, Any], bool]:
        dev = resolve_device(req.device)
        payload = req.model_dump()
        key = cache.make_key("twin", payload)
        cached = cache.get(key)
        if cached is not None:
            cached["cache_hit"] = True
            return cached, True

        sim = backend.run_twin(
            SimulationRequest(
                version=req.version,
                target_version=req.target_version,
                seed=req.seed,
                noise_level=req.noise_level,
                steps=req.steps,
                scale=req.scale,
                use_sparse=req.use_sparse,
                n_headings=req.n_headings,
            )
        )
        g = backend._load_graph(req.version)
        trajectory: dict[str, Any] | None = None
        if req.include_trajectory:
            import numpy as np
            from neuroos.twin.simulator import simulate_hold, transplant_params, wrap_angle
            g_run = g
            params = backend._load_params(req.version, req.seed, req.noise_level)
            if req.target_version and req.target_version != req.version:
                g_run = backend._load_graph(req.target_version)
                m = backend.adapter.load_transplant_map(req.version, req.target_version)
                params = transplant_params(params, m)
            headings = np.linspace(-np.pi, np.pi, req.n_headings, endpoint=False)
            sim_full = simulate_hold(
                g_run.signed_normalized_matrix(),
                g_run.family_masks(),
                params,
                headings,
                steps=req.steps,
                scale=req.scale,
                use_sparse=req.use_sparse,
            )
            err_mat = np.degrees(np.abs(wrap_angle(sim_full.decoded_theta - headings[:, None])))
            # Per-step mean error (deg) and mean EPG activity (trials x steps -> mean across trials or first heading)
            trajectory = {
                "headings_deg": np.degrees(headings).tolist(),
                "error_trace_deg": np.mean(err_mat, axis=0).tolist(),
                "amp_ratio_mean": np.mean(sim_full.bump_amplitude_ratio, axis=0).tolist(),
                "decoded_final_deg": np.degrees(sim_full.decoded_theta[:, -1]).tolist(),
                "epg_activity_trial0": sim_full.epg_activity[0].tolist(),
                "is_simulated_activity": True,
            }

        resp = TwinResponse(
            version=req.version,
            target_version=req.target_version,
            error_40=sim["error_40"],
            error_200=sim["error_200"],
            bump_lost_fraction=sim["bump_lost_fraction"],
            bump_lost_definition=sim["bump_lost_definition"],
            readout_amp_ratio_flag_fraction=sim["readout_amp_ratio_flag_fraction"],
            device_used=dev,
            epistemic_tag=sim["epistemic_tag"],
            trajectory=trajectory,
            provenance=_make_provenance(
                "neuroos.twin", EpistemicStatus.ESTABLISHED_V2, {"graph_sha": g.checksum}, payload, sim, repo_root
            ),
        ).model_dump()
        cache.set(key, resp)
        return resp, False

    @v1.post("/twin/simulate", response_model=TwinResponse, tags=["NeuroTwin"])
    def simulate_twin(req: TwinRequest) -> dict[str, Any]:
        res, _ = _exec_twin(req)
        return res

    def _exec_trust(req: TrustRequest) -> tuple[dict[str, Any], bool]:
        payload = req.model_dump()
        key = cache.make_key("trust", payload)
        cached = cache.get(key)
        if cached is not None:
            cached["cache_hit"] = True
            return cached, True
        out = backend.run_trust(req.source, req.target, s=req.s, seed=req.seed)
        g_s = backend._load_graph(req.source)
        g_t = backend._load_graph(req.target)
        diagnostics: dict[str, Any] | None = None
        if req.include_diagnostics:
            import numpy as np
            from neuroos.trust.exploratory_extensions import m1_finite_time_growth, m5_mode_resolved_drift, non_normal_diagnostics
            from neuroos.trust.slow_subspace import jacobian_spectrum, predict_slow_subspace_drift
            from neuroos.twin.simulator import settle_ring

            p = backend._load_params(req.source, req.seed, 0.0)
            idx_rev = backend.adapter.load_target_in_source_order(req.source, req.target)
            W_base = g_s.signed_normalized_matrix() * np.exp(p.g)[:, None]
            W_tgt = g_t.signed_normalized_matrix()[np.ix_(idx_rev, idx_rev)] * np.exp(p.g)[:, None]
            W_pert = W_base + req.s * (W_tgt - W_base)
            ring, theta, _ = settle_ring(W_base, g_s.family_masks(), p, n_headings=16)
            spec = jacobian_spectrum(ring, W_pert, stride=2)
            h1 = predict_slow_subspace_drift(ring, theta, W_base, W_pert, g_s.family_masks()["EPG"], p.R, p.r)
            m1 = m1_finite_time_growth(ring, W_base, W_pert, horizon_steps=200)
            m5 = m5_mode_resolved_drift(ring, theta, W_base, W_pert, g_s.family_masks()["EPG"], p.R, p.r)
            j0 = 0.5 * np.eye(g_s.n_neurons) + 0.5 * (ring[0] > 0)[:, None] * W_pert
            nn = non_normal_diagnostics(j0, max_steps=12)

            # 6x6 family delta matrix (W_tgt - W_base)
            fams = ["EPG", "PEN_a", "PEN_b", "PEG", "Delta7", "ER"]
            types_s = g_s.neurons["type"].astype(str)
            masks_f = {f: types_s.str.startswith(f).to_numpy() for f in fams}
            delta_w = W_tgt - W_base
            delta_mat = [[float(delta_w[np.ix_(masks_f[fa], masks_f[fb])].sum()) for fb in fams] for fa in fams]

            diagnostics = {
                "spectrum": {
                    "lam1": spec["lam1"],
                    "lam2": spec["lam2"],
                    "lam1_max": spec["lam1_max"],
                    "frac_unstable": spec["frac_unstable"],
                    "unstable_amplitude": spec["unstable_amplitude"],
                    "lam1_per_state": spec["lam1_per_state"].tolist(),
                    "lam2_per_state": spec["lam2_per_state"].tolist(),
                },
                "h1": {
                    "valid_fraction": h1["valid_fraction"],
                    "rho_max": h1["rho_max"],
                    "max_condition_number": h1["max_condition_number"],
                },
                "m1": {"z_theta": m1["z_theta"].tolist(), "delta_rho_theta": m1["delta_rho_theta"].tolist()},
                "m5": {"effective_speed": m5["effective_speed"].tolist(), "large_angle_warning": m5["large_angle_warning"]},
                "non_normal": {"henrici_relative": nn["henrici_relative"], "transient_amp_max": nn["transient_amp_max"]},
                "family_labels": fams,
                "family_delta_matrix": delta_mat,
                "same_fly": g_s.fly_id == g_t.fly_id,
            }

        resp = TrustResponse(
            source=req.source,
            target=req.target,
            wiring_map_distance=out["wiring_map_distance"],
            h1_valid=out["h1_valid"],
            m1_z_theta_mean=out["m1_z_theta_mean"],
            m5_regimes=out["m5_regimes"],
            diagnostics=diagnostics,
            provenance=_make_provenance(
                "neuroos.trust",
                EpistemicStatus.EXPLORATORY,
                {"source_sha": g_s.checksum, "target_sha": g_t.checksum},
                payload,
                {"h1_valid": out["h1_valid"], "m1_z_theta_mean": out["m1_z_theta_mean"]},
                repo_root,
            ),
        ).model_dump()
        cache.set(key, resp)
        return resp, False

    @v1.post("/trust/analyze", response_model=TrustResponse, tags=["NeuroTrust"])
    def analyze_trust(req: TrustRequest) -> dict[str, Any]:
        res, _ = _exec_trust(req)
        return res

    def _exec_causal(req: CausalRequest) -> tuple[dict[str, Any], bool]:
        payload = req.model_dump()
        key = cache.make_key("causal", payload)
        cached = cache.get(key)
        if cached is not None:
            cached["cache_hit"] = True
            return cached, True
        import numpy as np

        g = backend._load_graph(req.version)
        p = backend._load_params(req.version, seed=req.seed, noise_level=0.0)
        headings = np.linspace(-np.pi, np.pi, req.n_headings, endpoint=False)
        out = run_silencing_intervention(
            g, p, target_prefix=req.target_prefix, headings=headings, steps=req.steps,
            n_random_controls=req.n_random_controls, control_seed=req.seed,
        )
        resp = CausalResponse(
            version=out["version"],
            target_prefix=out["target_prefix"],
            n_silenced=out["n_silenced"],
            pre_error_40=out["pre_error_40"],
            post_error_40=out["post_error_40"],
            pre_error_200=out["pre_error_200"],
            post_error_200=out["post_error_200"],
            random_control_error_40_mean=out["random_control_error_40_mean"],
            excess_error_40_vs_random=out["excess_error_40_vs_random"],
            pre_geometry=out["pre_geometry"],
            post_geometry=out["post_geometry"],
            silenced_indices=out["silenced_indices"],
            disclaimer=out["disclaimer"],
            provenance=_make_provenance(
                "neuroos.causal",
                EpistemicStatus.IN_SILICO_CAUSAL,
                {"graph_sha": g.checksum},
                payload,
                {"post_error_40": out["post_error_40"]},
                repo_root,
            ),
        ).model_dump()
        cache.set(key, resp)
        return resp, False

    @v1.post("/causal/intervene", response_model=CausalResponse, tags=["NeuroCausal"])
    def intervene_causal(req: CausalRequest) -> dict[str, Any]:
        res, _ = _exec_causal(req)
        return res

    def _exec_proof(req: ProofRequest) -> tuple[dict[str, Any], bool]:
        payload = req.model_dump()
        key = cache.make_key("proof", payload)
        cached = cache.get(key)
        if cached is not None:
            cached["cache_hit"] = True
            return cached, True
        out = backend.run_proof(req.version, release_b=req.release_b, seed=req.seed)
        g = backend._load_graph(req.version)
        resp = ProofResponse(
            version=req.version,
            top_edges=out["top_edges"],
            release_diff=out.get("release_diff"),
            provenance=_make_provenance(
                "neuroos.proof", EpistemicStatus.EXPLORATORY, {"graph_sha": g.checksum}, payload, {}, repo_root
            ),
        ).model_dump()
        cache.set(key, resp)
        return resp, False

    @v1.post("/proof/prioritize", response_model=ProofResponse, tags=["NeuroProof"])
    def prioritize_proof(req: ProofRequest) -> dict[str, Any]:
        res, _ = _exec_proof(req)
        return res

    def _exec_experiment(req: ExperimentRequest) -> tuple[dict[str, Any], bool]:
        payload = req.model_dump()
        key = cache.make_key("experiment", payload)
        cached = cache.get(key)
        if cached is not None:
            cached["cache_hit"] = True
            return cached, True
        out = backend.run_experiment([c.model_dump() for c in req.candidates])
        resp = ExperimentResponse(
            ranked_designs=out["ranked_designs"],
            provenance=_make_provenance(
                "neuroos.experiment", EpistemicStatus.EXPLORATORY, {}, payload, {}, repo_root
            ),
        ).model_dump()
        cache.set(key, resp)
        return resp, False

    @v1.post("/experiment/design", response_model=ExperimentResponse, tags=["NeuroExperiment"])
    def design_experiment(req: ExperimentRequest) -> dict[str, Any]:
        res, _ = _exec_experiment(req)
        return res

    def _exec_reproduce(_: dict[str, Any]) -> tuple[dict[str, Any], bool]:
        out = backend.run_reproduce()
        resp = ReproduceResponse(
            parity={k: v for k, v in out["parity"].items() if k != "records"},
            provenance=out["manifest"],
        ).model_dump()
        return resp, False

    @v1.post("/reproduce/verify", response_model=ReproduceResponse, tags=["NeuroReproduce"])
    def verify_reproduce() -> dict[str, Any]:
        res, _ = _exec_reproduce({})
        return res

    _dispatch: dict[str, tuple[Any, Any]] = {
        "twin": (TwinRequest, _exec_twin),
        "trust": (TrustRequest, _exec_trust),
        "causal": (CausalRequest, _exec_causal),
        "proof": (ProofRequest, _exec_proof),
        "experiment": (ExperimentRequest, _exec_experiment),
        "reproduce": (None, _exec_reproduce),
    }

    @v1.post("/jobs", response_model=JobStatusResponse, status_code=202, tags=["Jobs"])
    def submit_job(req: JobSubmitRequest) -> dict[str, Any]:
        schema_cls, runner = _dispatch[req.module]
        parsed = schema_cls(**req.payload) if schema_cls is not None else req.payload
        return jobs.submit(req.module, lambda: runner(parsed))

    @v1.get("/jobs", response_model=list[JobStatusResponse], tags=["Jobs"])
    def list_jobs(limit: int = 50) -> list[dict[str, Any]]:
        return jobs.list_jobs(limit=limit)

    @v1.get("/jobs/{job_id}", response_model=JobStatusResponse, tags=["Jobs"])
    def get_job(job_id: str) -> dict[str, Any]:
        rec = jobs.get(job_id)
        if rec is None:
            raise KeyError(f"Job not found: {job_id}")
        return rec

    @v1.delete("/jobs/{job_id}", response_model=JobStatusResponse, tags=["Jobs"])
    def cancel_job(job_id: str) -> dict[str, Any]:
        rec = jobs.cancel(job_id)
        if rec is None:
            raise KeyError(f"Job not found: {job_id}")
        return rec

    @v1.post("/proof/verify-fd", tags=["NeuroProof"])
    def proof_verify_fd(req: dict[str, Any]) -> dict[str, Any]:
        from neuroos.proof.prioritizer import verify_sensitivity_nonlinear_fd
        version = str(req.get("version", "fafb"))
        edges = [tuple(map(int, pair)) for pair in req.get("edge_pairs", [])]
        if not edges:
            raise ValueError("edge_pairs must be a non-empty list of [pre_idx, post_idx]")
        g = backend._load_graph(version)
        p = backend._load_params(version, seed=int(req.get("seed", 0)), noise_level=0.0)
        rows = verify_sensitivity_nonlinear_fd(g, p, edges, n_headings=16)
        return {"version": version, "results": rows, "epistemic_tag": EpistemicStatus.EXPLORATORY.value}

    @v1.post("/experiment/stats", tags=["NeuroExperiment"])
    def experiment_stats(req: dict[str, Any]) -> dict[str, Any]:
        import numpy as np
        from neuroos.experiment.design import exact_fly_sign_flip, tost_equivalence_ci
        effects = np.asarray(req.get("fly_effects", []), dtype=np.float64)
        diffs = np.asarray(req.get("tost_diffs", []), dtype=np.float64)
        margin = float(req.get("margin", 15.0))
        out: dict[str, Any] = {"epistemic_tag": EpistemicStatus.V3_AUDIT.value}
        if len(effects) > 0:
            out["sign_flip"] = exact_fly_sign_flip(effects)
        if len(diffs) >= 3:
            out["tost"] = tost_equivalence_ci(diffs, margin=margin)
        return out

    @v1.get("/reproduce/export-script", tags=["NeuroReproduce"])
    def export_reproduce_script(version: str = "fafb", steps: int = 40, seed: int = 0) -> Response:
        script = (
            "from neuroos.api.contracts import NeuroOSBackend, SimulationRequest\n\n"
            "backend = NeuroOSBackend('references')\n"
            f"res = backend.run_twin(SimulationRequest(version={version!r}, steps={steps}, seed={seed}))\n"
            "print('error_40:', res['error_40'], 'bump_lost:', res['bump_lost_fraction'])\n"
        )
        return Response(content=script, media_type="text/x-python")

    @v1.get("/anatomy/meshes/{version}", tags=["Anatomy"])
    def anatomy_meshes(version: str) -> dict[str, Any]:
        backend._load_graph(version)
        return list_available_meshes(version)

    @v1.get("/anatomy/mesh/{version}/{region_code}", tags=["Anatomy"])
    def anatomy_mesh(version: str, region_code: str) -> dict[str, Any]:
        backend._load_graph(version)
        return load_neuropil_mesh(version, region_code)

    # --- Phase 5E: Laboratory Projects, Sweeps, Data Import Wizard, Reports, & Demos ---
    @v1.get("/projects", tags=["Projects"])
    def list_projects(search: str = "", tag: str = "") -> list[dict[str, Any]]:
        return projects.list_projects(search=search, tag=tag)

    @v1.post("/projects", status_code=201, tags=["Projects"])
    def create_project(req: dict[str, Any]) -> dict[str, Any]:
        name = str(req.get("name", "")).strip()
        if not name:
            raise ValueError("Project name is required")
        return projects.create_project(
            name,
            description=str(req.get("description", "")),
            owner=str(req.get("owner", "local-researcher")),
            tags=list(req.get("tags", [])),
            active_dataset=str(req.get("active_dataset", "fafb")),
            presets=list(req.get("presets", [])),
        )

    @v1.post("/projects/import", status_code=201, tags=["Projects"])
    def import_project(bundle: dict[str, Any]) -> dict[str, Any]:
        return projects.import_project(bundle)

    @v1.get("/projects/{project_id}", tags=["Projects"])
    def get_project(project_id: str) -> dict[str, Any]:
        return projects.get_project(project_id)

    @v1.patch("/projects/{project_id}", tags=["Projects"])
    def update_project(project_id: str, patch: dict[str, Any]) -> dict[str, Any]:
        return projects.update_project(project_id, patch)

    @v1.delete("/projects/{project_id}", tags=["Projects"])
    def delete_project(project_id: str) -> dict[str, Any]:
        if not projects.delete_project(project_id):
            raise KeyError(f"Project not found: {project_id}")
        return {"deleted": True, "project_id": project_id}

    @v1.post("/projects/{project_id}/experiments", status_code=201, tags=["Projects"])
    def add_project_experiment(project_id: str, req: dict[str, Any]) -> dict[str, Any]:
        return projects.add_experiment(
            project_id,
            name=str(req.get("name", "Experiment")),
            module=str(req.get("module", "twin")),
            dataset_version=str(req.get("dataset_version", "fafb")),
            epistemic_tag=str(req.get("epistemic_tag", "EXPLORATORY")),
            params=dict(req.get("params", {})),
            result=dict(req.get("result", {})),
            tags=list(req.get("tags", [])),
            notes=str(req.get("notes", "")),
        )

    @v1.post("/projects/{project_id}/experiments/{exp_id}/duplicate", status_code=201, tags=["Projects"])
    def duplicate_project_experiment(project_id: str, exp_id: str, req: dict[str, Any] | None = None) -> dict[str, Any]:
        return projects.duplicate_experiment(project_id, exp_id, new_name=(req or {}).get("name"))

    @v1.post("/projects/{project_id}/annotations", status_code=201, tags=["Projects"])
    def add_project_annotation(project_id: str, req: dict[str, Any]) -> dict[str, Any]:
        note = str(req.get("note", "")).strip()
        if not note:
            raise ValueError("Annotation note is required")
        return projects.add_annotation(
            project_id,
            note=note,
            body_id=req.get("body_id"),
            region_code=req.get("region_code"),
            tags=list(req.get("tags", [])),
        )

    @v1.get("/projects/{project_id}/export", tags=["Projects"])
    def export_project(project_id: str) -> dict[str, Any]:
        return projects.export_project(project_id)

    @v1.get("/projects/{project_id}/report", tags=["Projects"])
    def generate_project_report(project_id: str) -> Response:
        proj = projects.get_project(project_id)
        lines = [
            f"# NeuroOS Research Report: {proj['name']}",
            f"**Project ID:** `{proj['project_id']}` | **Active Dataset:** `{proj['active_dataset']}` | **Owner:** `{proj['owner']}`",
            "",
            f"{proj['description']}" if proj["description"] else "",
            "## Saved Experiments",
            "| Name | Module | Dataset | Epistemic Status | Created |",
            "|---|---|---|---|---|",
        ]
        for e in proj["experiments"]:
            lines.append(f"| {e['name']} | {e['module']} | {e['dataset_version']} | `{e['epistemic_tag']}` | {e['created_at_utc']} |")
        lines.extend(["", "## Annotations", ""])
        for a in proj["annotations"]:
            target = a.get("body_id") or a.get("region_code") or "general"
            lines.append(f"- **[{target}]** {a['note']}")
        lines.extend([
            "",
            "## Citations & Provenance",
            "- FlyWire FAFB v783: Dorkenwald et al., Nature (2024); Schlegel et al., Nature (2024), Zenodo DOI: 10.5281/zenodo.10877326 (CC BY 4.0).",
            "- ConnectomeTwin / ChessFly: arXiv:2610.29205v2.",
        ])
        return Response(content="\n".join(lines), media_type="text/markdown")

    @v1.post("/experiments/sweep", tags=["Jobs"])
    def run_sweep(req: dict[str, Any]) -> dict[str, Any]:
        return run_parameter_sweep(
            backend,
            versions=list(req.get("versions", ["fafb"])),
            scales=[float(x) for x in req.get("scales", [1.0])],
            seeds=[int(x) for x in req.get("seeds", [0])],
            steps=int(req.get("steps", 40)),
            n_headings=int(req.get("n_headings", 16)),
            device=str(req.get("device", "auto")),
            max_budget_runs=int(req.get("max_budget_runs", 24)),
        )

    @v1.get("/import/formats", tags=["Datasets"])
    def import_formats() -> dict[str, Any]:
        return SUPPORTED_FORMATS

    @v1.post("/import/validate", tags=["Datasets"])
    def import_validate(req: dict[str, Any]) -> dict[str, Any]:
        return validate_import_payload(
            format_kind=str(req.get("format_kind", "")),
            content=str(req.get("content", "")),
            dataset_name=str(req.get("dataset_name", "untitled")),
            coordinate_space=str(req.get("coordinate_space", "FAFB14")),
            units=str(req.get("units", "micrometers")),
            provenance_source=str(req.get("provenance_source", "user_upload")),
        )

    @v1.post("/demos/{demo_id}", tags=["NeuroReproduce"])
    def execute_demo(demo_id: str) -> dict[str, Any]:
        return run_demonstration(backend, demo_id)

    # --- Phase 5F: Whole-Brain Index & Circuit Discovery ---
    @v1.get("/whole-brain/stats", tags=["Anatomy"])
    def whole_brain_stats() -> dict[str, Any]:
        return _get_wb().stats()

    @v1.get("/whole-brain/neuropils", tags=["Anatomy"])
    def whole_brain_neuropils(limit: int = 100) -> list[dict[str, Any]]:
        return _get_wb().neuropil_stats(limit=limit)

    @v1.get("/whole-brain/neurons", tags=["Anatomy"])
    def whole_brain_neurons(
        q: str = "",
        neuropil: str = "",
        simulation_supported_only: bool = False,
        limit: int = 50,
        offset: int = 0,
    ) -> dict[str, Any]:
        return _get_wb().search_neurons(
            q=q,
            neuropil=neuropil,
            simulation_supported_only=simulation_supported_only,
            limit=limit,
            offset=offset,
        )

    @v1.get("/circuits/{version}/partners/{node_ref}", tags=["Anatomy"])
    def circuit_partners(
        version: str,
        node_ref: str,
        direction: str = "both",
        min_weight: float = 1.0,
        limit: int = 25,
    ) -> dict[str, Any]:
        return circuits.get_partners(version, node_ref, direction=direction, min_weight=min_weight, limit=limit)

    @v1.post("/circuits/{version}/pathways", tags=["Anatomy"])
    def circuit_pathways(version: str, req: dict[str, Any]) -> dict[str, Any]:
        return circuits.find_pathways(
            version,
            req["source"],
            req["target"],
            max_hops=int(req.get("max_hops", 3)),
            min_weight=float(req.get("min_weight", 1.0)),
            max_paths=int(req.get("max_paths", 15)),
        )

    @v1.post("/circuits/{version}/subnetwork", tags=["Anatomy"])
    def circuit_subnetwork(version: str, req: dict[str, Any]) -> dict[str, Any]:
        return circuits.extract_subnetwork(
            version,
            list(req.get("seed_refs", [])),
            hops=int(req.get("hops", 1)),
            min_weight=float(req.get("min_weight", 5.0)),
            max_nodes=int(req.get("max_nodes", 60)),
        )

    # --- Phase 5G: Biological Simulation & Virtual Laboratory ---
    def _load_biophys_graph(cfg: SimulationConfig) -> tuple[Any, Any, bool]:
        if cfg.n_neurons is not None:
            return None, None, True
        g = backend._load_graph(cfg.dataset_version)
        W_signed = g.signed_normalized_matrix()
        from scipy import sparse as _sp

        return _sp.csr_matrix(W_signed), np.asarray(g.signs, dtype=np.float64), False

    @v1.get("/ready", tags=["Health"])
    def readiness() -> dict[str, Any]:
        return {"status": "ready", "references_exists": ref_path.exists()}

    @v1.post("/biophys/estimate", tags=["NeuroTwin"])
    def biophys_estimate(cfg: SimulationConfig) -> dict[str, Any]:
        W_s, _, _ = _load_biophys_graph(cfg)
        n_n = cfg.n_neurons or W_s.shape[0]
        n_e = int(W_s.nnz) if W_s is not None else n_n * 10
        return estimate_simulation_resources(
            n_neurons=n_n,
            n_edges=n_e,
            n_steps=max(1, int(round(cfg.duration_ms / cfg.dt_ms))),
            delay_steps=int(round(cfg.delay_ms / cfg.dt_ms)),
            precision=cfg.precision,
            n_recorded=cfg.max_record_neurons,
        )

    @v1.post("/biophys/simulate", tags=["NeuroTwin"])
    def biophys_simulate(cfg: SimulationConfig) -> dict[str, Any]:
        W_s, signs, is_syn = _load_biophys_graph(cfg)
        res = run_biological_simulation(cfg, W_signed=W_s, signs=signs, is_synthetic=is_syn)
        res["electrophysiology"] = analyze_electrophysiology(res)
        return res

    @v1.post("/biophys/voltage-clamp", tags=["NeuroTwin"])
    def biophys_voltage_clamp(req: dict[str, Any]) -> dict[str, Any]:
        return run_voltage_clamp(
            v_hold_mv=float(req.get("v_hold_mv", -65.0)),
            v_step_mv=float(req.get("v_step_mv", -20.0)),
            duration_ms=float(req.get("duration_ms", 100.0)),
            dt_ms=float(req.get("dt_ms", 0.25)),
        )

    @v1.post("/biophys/fi-curve", tags=["NeuroTwin"])
    def biophys_fi_curve(req: dict[str, Any]) -> dict[str, Any]:
        cfg = SimulationConfig(**req.get("config", {}))
        W_s, signs, _ = _load_biophys_graph(cfg)
        amps = [float(x) for x in req.get("amplitudes_na", [0.5, 1.0, 1.5, 2.0, 2.5, 3.0])]
        return compute_fi_curve(cfg, amps, W_signed=W_s, signs=signs)

    @v1.post("/biophys/perturb", tags=["NeuroCausal"])
    def biophys_perturb(req: dict[str, Any]) -> dict[str, Any]:
        cfg = SimulationConfig(**req.get("config", {}))
        W_s, signs, _ = _load_biophys_graph(cfg)
        if W_s is None:
            from neuroos.biophys.engine import _build_synthetic_ei_sparse

            W_s, signs = _build_synthetic_ei_sparse(cfg.n_neurons or 68, seed=cfg.seed)
        return run_perturbation_experiment(
            cfg,
            kind=str(req.get("kind", "silencing")),  # type: ignore[arg-type]
            target_indices=[int(x) for x in req.get("target_indices", [0, 1, 2])],
            W_signed=W_s,
            signs=signs,
            magnitude=float(req.get("magnitude", 0.5)),
            n_trials=int(req.get("n_trials", 3)),
            n_random_controls=int(req.get("n_random_controls", 2)),
        )

    @v1.post("/biophys/plasticity", tags=["NeuroTwin"])
    def biophys_plasticity(req: dict[str, Any]) -> dict[str, Any]:
        return run_plasticity_protocol(
            n_pre=int(req.get("n_pre", 10)),
            duration_ms=float(req.get("duration_ms", 200.0)),
            a_plus=float(req.get("a_plus", 0.015)),
            a_minus=float(req.get("a_minus", 0.012)),
            neuromodulator_gain=float(req.get("neuromodulator_gain", 1.0)),
            seed=int(req.get("seed", 0)),
        )

    @v1.post("/biophys/dynamics", tags=["NeuroTrust"])
    def biophys_dynamics(cfg: SimulationConfig) -> dict[str, Any]:
        W_s, signs, is_syn = _load_biophys_graph(cfg)
        if W_s is None:
            from neuroos.biophys.engine import _build_synthetic_ei_sparse

            W_s, signs = _build_synthetic_ei_sparse(cfg.n_neurons or 68, seed=cfg.seed)
        sim = run_biological_simulation(cfg, W_signed=W_s, signs=signs, is_synthetic=is_syn)
        return analyze_network_dynamics(W_s.toarray(), np.asarray(sim["v_traces_mv"]))

    @v1.post("/biophys/closed-loop", tags=["NeuroTwin"])
    def biophys_closed_loop(req: dict[str, Any]) -> dict[str, Any]:
        return run_closed_loop_environment(
            n_steps=int(req.get("n_steps", 80)),
            angular_velocity_deg_per_step=float(req.get("angular_velocity_deg_per_step", 3.0)),
            sensory_noise_deg=float(req.get("sensory_noise_deg", 2.0)),
            feedback_gain=float(req.get("feedback_gain", 0.85)),
            seed=int(req.get("seed", 0)),
        )

    # --- Phase 5H: NeuroAI Scientific Intelligence & Autonomous Research Lab ---
    ai_kb = ScientificKnowledgeBase(repo_root)
    ai_registry = RestrictedToolRegistry(audit_path=store_path / "ai_audit.jsonl")
    ai_registry.register("whole_brain_stats", lambda: _get_wb().stats(), description="Query 139k FAFB v783 whole-brain stats")
    ai_registry.register("run_twin", lambda **kw: backend.run_twin(SimulationRequest(**kw)), description="Run NeuroTwin compass simulation")
    ai_registry.register("run_trust", lambda **kw: backend.run_trust(**kw), description="Run NeuroTrust cross-reconstruction analysis", requires_approval=True, estimated_cost="medium")
    ai_registry.register("run_causal", lambda **kw: _exec_causal(CausalRequest(**kw))[0], description="Run NeuroCausal in-silico ablation", requires_approval=True, estimated_cost="medium")
    ai_registry.register("biophys_simulate", lambda **kw: biophys_simulate(SimulationConfig(**kw)), description="Run BioLab biophysical simulation", requires_approval=True, estimated_cost="medium")
    ai_assistant = NeuroAIAssistant(knowledge=ai_kb, registry=ai_registry)

    @v1.get("/ai/providers", tags=["NeuroReproduce"])
    def ai_providers() -> dict[str, Any]:
        return ai_assistant.list_providers()

    @v1.get("/ai/tools", tags=["NeuroReproduce"])
    def ai_tools() -> list[dict[str, Any]]:
        return ai_registry.list_tools()

    @v1.post("/ai/query", tags=["NeuroReproduce"])
    def ai_query(req: dict[str, Any]) -> dict[str, Any]:
        return ai_assistant.query(
            str(req.get("prompt", "")),
            session_id=str(req.get("session_id", "default")),
            provider=str(req.get("provider", "deterministic")),
            model=str(req.get("model", "nexus-qwen:latest")),
            external_authorized=bool(req.get("external_authorized", False)),
            approved_tools=bool(req.get("approved_tools", False)),
        )

    @v1.post("/ai/knowledge/search", tags=["NeuroReproduce"])
    def ai_knowledge_search(req: dict[str, Any]) -> list[dict[str, Any]]:
        return ai_kb.search(str(req.get("query", "")), top_k=int(req.get("top_k", 5)))

    @v1.post("/ai/knowledge/verify-citation", tags=["NeuroReproduce"])
    def ai_verify_citation(req: dict[str, Any]) -> dict[str, Any]:
        return ai_kb.verify_citation(str(req.get("citation", "")))

    @v1.get("/ai/hypotheses", tags=["NeuroExperiment"])
    def ai_hypotheses(domain: str = "") -> dict[str, Any]:
        return generate_and_rank_hypotheses(domain=domain)

    @v1.post("/ai/auto-experiment/plan", tags=["NeuroExperiment"])
    def ai_auto_plan(req: dict[str, Any]) -> dict[str, Any]:
        return build_experiment_plan(
            goal=str(req.get("goal", "Delta7 silencing specificity")),
            dataset_version=str(req.get("dataset_version", "fafb")),
            target_prefix=str(req.get("target_prefix", "Delta7")),
            n_seeds=int(req.get("n_seeds", 2)),
            max_budget_runs=int(req.get("max_budget_runs", 8)),
        )

    @v1.post("/ai/auto-experiment/execute", tags=["NeuroExperiment"])
    def ai_auto_execute(req: dict[str, Any]) -> dict[str, Any]:
        return execute_experiment_plan(req["plan"], ai_registry, approved=bool(req.get("approved", False)))

    @v1.post("/ai/fit", tags=["NeuroTwin"])
    def ai_fit(req: dict[str, Any]) -> dict[str, Any]:
        return fit_lif_to_synthetic_ground_truth(
            true_tau_m_ms=float(req.get("true_tau_m_ms", 18.0)),
            true_r_m_mohm=float(req.get("true_r_m_mohm", 12.0)),
            method=str(req.get("method", "differential_evolution")),
            max_evals=int(req.get("max_evals", 20)),
            seed=int(req.get("seed", 0)),
        )

    @v1.post("/ai/predict", tags=["NeuroCausal"])
    def ai_predict(req: dict[str, Any]) -> dict[str, Any]:
        return train_and_evaluate_predictor(
            backend,
            dataset_version=str(req.get("dataset_version", "fafb")),
            n_samples=int(req.get("n_samples", 20)),
            seed=int(req.get("seed", 0)),
        )

    @v1.post("/ai/discover", tags=["Anatomy"])
    def ai_discover(req: dict[str, Any]) -> dict[str, Any]:
        return discover_circuit_structure(
            backend,
            dataset_version=str(req.get("dataset_version", "fafb")),
            min_weight=float(req.get("min_weight", 5.0)),
        )

    @v1.post("/ai/optimize", tags=["NeuroExperiment"])
    def ai_optimize(req: dict[str, Any]) -> dict[str, Any]:
        return run_budget_optimization(
            target_rate_hz=float(req.get("target_rate_hz", 30.0)),
            budget_evals=int(req.get("budget_evals", 10)),
            seed=int(req.get("seed", 0)),
        )

    @v1.post("/ai/schedule", tags=["Health"])
    def ai_schedule(req: dict[str, Any]) -> dict[str, Any]:
        if req.get("benchmark", False):
            return benchmark_cpu_vs_gpu_repeated(
                n_neurons=int(req.get("n_neurons", 433)),
                duration_ms=float(req.get("duration_ms", 20.0)),
                n_repeats=int(req.get("n_repeats", 3)),
            )
        return recommend_compute_device(
            n_neurons=int(req.get("n_neurons", 433)),
            n_edges=int(req.get("n_edges", 4330)),
            model_type=str(req.get("model_type", "lif")),
            duration_ms=float(req.get("duration_ms", 100.0)),
            batch_size=int(req.get("batch_size", 1)),
        )

    @v1.post("/ai/evidence/audit", tags=["NeuroReproduce"])
    def ai_evidence_audit(req: dict[str, Any]) -> dict[str, Any]:
        return evaluate_scientific_reliability(
            claim=str(req.get("claim", "")),
            epistemic_tag=str(req.get("epistemic_tag", "EXPLORATORY")),
            n_animals=req.get("n_animals"),
            n_seeds=int(req.get("n_seeds", 1)),
            effect_size=req.get("effect_size"),
            p_values=req.get("p_values"),
            has_negative_control=bool(req.get("has_negative_control", False)),
            cross_reconstruction_tested=bool(req.get("cross_reconstruction_tested", False)),
            leakage_checked=bool(req.get("leakage_checked", True)),
        )

    # --- Phase 5B: Anatomical Engine Endpoints ---
    @v1.get("/anatomy/coverage/{version}", tags=["Anatomy"])
    def anatomy_coverage(version: str) -> dict[str, Any]:
        g = backend._load_graph(version)
        return get_dataset_coverage(version, g, ref_path)

    @v1.get("/anatomy/regions/{version}", tags=["Anatomy"])
    def anatomy_regions(version: str) -> dict[str, Any]:
        g = backend._load_graph(version)
        return get_region_hierarchy(version, g)

    @v1.get("/anatomy/neurons/{version}", tags=["Anatomy"])
    def anatomy_neurons(version: str) -> dict[str, Any]:
        g = backend._load_graph(version)
        return get_neuron_metadata(version, g, ref_path)

    @v1.get("/anatomy/manifest/{version}", tags=["Anatomy"])
    def anatomy_manifest(version: str) -> dict[str, Any]:
        g = backend._load_graph(version)
        cov = get_dataset_coverage(version, g, ref_path)
        if not cov["has_skeletons"]:
            raise NotImplementedError(f"No archived 3D skeleton manifest for {version}; external adapter required.")
        return load_anatomy_manifest(ref_path)

    @v1.get("/anatomy/geometry/{version}", tags=["Anatomy"])
    def anatomy_geometry(version: str, lod: str = Query("full", pattern="^(full|overview)$")) -> Response:
        g = backend._load_graph(version)
        cov = get_dataset_coverage(version, g, ref_path)
        if not cov["has_skeletons"]:
            raise NotImplementedError(
                f"No archived CTSK0001 geometry for {version} ({cov['coordinate_space']}); "
                "never substitute another animal's morphology."
            )
        ctsk_path = get_ctsk_path(ref_path, lod=lod)
        raw = ctsk_path.read_bytes()
        parsed = parse_ctsk_bundle(raw, expected_neurons=433)
        return Response(
            content=raw,
            media_type="application/octet-stream",
            headers={
                "X-CTSK-SHA256": parsed["sha256"],
                "X-CTSK-LOD": lod,
                "X-CTSK-Segments": str(parsed["total_segments"]),
            },
        )

    @v1.get("/anatomy/synapses/{version}", tags=["Anatomy"])
    def anatomy_synapses(version: str) -> dict[str, Any]:
        g = backend._load_graph(version)
        cov = get_dataset_coverage(version, g, ref_path)
        raise NotImplementedError(
            f"3D pre/post synapse coordinates for {version} ({cov['coordinate_space']}) "
            "are not archived locally and require an external CAVE/neuPrint adapter."
        )

    @v1.get("/anatomy/provenance/{version}", tags=["Anatomy"])
    def anatomy_provenance(version: str) -> dict[str, Any]:
        g = backend._load_graph(version)
        return get_anatomy_provenance(version, g, ref_path)

    # --- Phase 5I Multi-Species & Comparative Connectomics ---
    @v1.get("/multispecies/datasets", tags=["MultiSpecies"])
    def multispecies_datasets() -> list[dict[str, Any]]:
        return list_registered_datasets()

    @v1.get("/multispecies/capabilities", tags=["MultiSpecies"])
    def multispecies_capabilities() -> list[dict[str, Any]]:
        return get_multispecies_capability_matrix()

    @v1.get("/multispecies/presets", tags=["MultiSpecies"])
    def multispecies_presets() -> dict[str, Any]:
        return SPECIES_SIM_PRESETS

    @v1.get("/multispecies/datasets/{dataset_id}/summary", tags=["MultiSpecies"])
    def multispecies_dataset_summary(
        dataset_id: str,
        max_nodes: int | None = Query(None, ge=1, le=10000),
    ) -> dict[str, Any]:
        uc = load_species_dataset(
            dataset_id,
            references_dir=ref_path,
            species_data_root=repo_root / "data" / "species",
            max_nodes=max_nodes,
        )
        summary = uc.to_json_summary()
        summary["metrics"] = compute_network_metrics(uc, n_null_models=2, seed=0)
        return summary

    @v1.post("/multispecies/compare", tags=["MultiSpecies"])
    def multispecies_compare(payload: dict[str, Any]) -> dict[str, Any]:
        dataset_ids = [str(x) for x in payload.get("dataset_ids", ["fafb", "mcns"])]
        allow_cross_modality = bool(payload.get("allow_cross_modality", False))
        graphs = [
            load_species_dataset(
                ds_id,
                references_dir=ref_path,
                species_data_root=repo_root / "data" / "species",
            )
            for ds_id in dataset_ids
        ]
        return compare_connectomes(graphs, allow_cross_modality=allow_cross_modality)

    @v1.post("/multispecies/analogy", tags=["MultiSpecies"])
    def multispecies_analogy(payload: dict[str, Any]) -> dict[str, Any]:
        ds_a = str(payload.get("dataset_a", "fafb"))
        ds_b = str(payload.get("dataset_b", "mcns"))
        role = str(payload.get("circuit_role", "navigation"))
        g_a = load_species_dataset(ds_a, references_dir=ref_path, species_data_root=repo_root / "data" / "species")
        g_b = load_species_dataset(ds_b, references_dir=ref_path, species_data_root=repo_root / "data" / "species")
        return analyze_circuit_similarity(g_a, g_b, circuit_role=role)

    @v1.post("/multispecies/simulate", tags=["MultiSpecies"])
    def multispecies_simulate(payload: dict[str, Any]) -> dict[str, Any]:
        dataset_id = str(payload.get("dataset_id", "fafb"))
        uc = load_species_dataset(
            dataset_id,
            references_dir=ref_path,
            species_data_root=repo_root / "data" / "species",
        )
        return run_multispecies_simulation(
            uc,
            duration_ms=float(payload.get("duration_ms", 100.0)),
            dt_ms=float(payload.get("dt_ms", 0.5)),
            gap_junction_conductance=payload.get("gap_junction_conductance"),
            stimulus_amplitude_na=float(payload.get("stimulus_amplitude_na", 0.8)),
            ablation_indices=payload.get("ablation_indices"),
            species_preset=payload.get("species_preset"),
            seed=int(payload.get("seed", 0)),
        )

    @v1.post("/multispecies/ai-query", tags=["MultiSpecies"])
    def multispecies_ai_query(payload: dict[str, Any]) -> dict[str, Any]:
        return run_comparative_ai_query(
            query=str(payload.get("query", "")),
            dataset_ids=[str(x) for x in payload.get("dataset_ids", ["fafb", "mcns"])],
            target_species=payload.get("target_species"),
        )

    # --- Phase 5J NeuroCompute, Scheduler, Budget, Storage, HPC & Cloud ---
    compute_store = PersistentComputeStore(store_path / "compute")
    compute_budget = NeuroBudgetEngine(compute_store)
    compute_storage = ScientificStorageManager(store_path / "storage")
    compute_engine = NeuroComputeEngine(compute_store, budget=compute_budget)
    compute_scheduler = NeuroScheduler()
    compute_monitor = ComputeMonitor(compute_store, compute_budget, compute_storage)
    slurm_adapter = SlurmAdapter()

    @v1.get("/compute/monitor", tags=["Compute"])
    def compute_monitor_snapshot() -> dict[str, Any]:
        return compute_monitor.snapshot()

    @v1.get("/compute/jobs", tags=["Compute"])
    def compute_list_jobs(state: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
        return compute_store.list_jobs(state=state, limit=limit)

    @v1.post("/compute/jobs", tags=["Compute"])
    def compute_submit_job(payload: dict[str, Any]) -> dict[str, Any]:
        spec = JobSpec(**payload)
        return compute_engine.submit_and_run(spec, actor=spec.owner)

    @v1.get("/compute/jobs/{job_id}", tags=["Compute"])
    def compute_get_job(job_id: str) -> dict[str, Any]:
        return compute_store.get_job(job_id)

    @v1.delete("/compute/jobs/{job_id}", tags=["Compute"])
    def compute_cancel_job(job_id: str, actor: str = "local_researcher", role: str = "researcher") -> dict[str, Any]:
        return compute_store.cancel_job(job_id, actor=actor, role=role)

    @v1.post("/compute/jobs/recover", tags=["Compute"])
    def compute_recover_jobs() -> list[dict[str, Any]]:
        return compute_store.recover_stale_running_jobs()

    @v1.post("/compute/schedule", tags=["Compute"])
    def compute_schedule_eval(payload: dict[str, Any]) -> dict[str, Any]:
        return compute_scheduler.evaluate_job(**payload)

    @v1.get("/compute/budget", tags=["Compute"])
    def compute_budget_report() -> dict[str, Any]:
        return compute_budget.utilization_report()

    @v1.get("/compute/storage", tags=["Compute"])
    def compute_storage_report() -> dict[str, Any]:
        return compute_storage.storage_stats()

    @v1.get("/compute/workers", tags=["Compute"])
    def compute_list_workers() -> list[dict[str, Any]]:
        return compute_store.list_workers()

    @v1.post("/compute/hpc/slurm-script", tags=["Compute"])
    def compute_slurm_script(payload: dict[str, Any]) -> dict[str, Any]:
        return slurm_adapter.generate_script(**payload)

    @v1.get("/compute/hpc/profiles", tags=["Compute"])
    def compute_hpc_profiles() -> dict[str, Any]:
        return CLUSTER_PROFILES

    @v1.get("/compute/cloud/templates", tags=["Compute"])
    def compute_cloud_templates() -> dict[str, Any]:
        return CLOUD_PROVIDER_TEMPLATES

    @v1.post("/compute/gpu/batch", tags=["Compute"])
    def compute_gpu_batch(payload: dict[str, Any]) -> dict[str, Any]:
        return run_gpu_batched_simulation(**payload)

    @v1.post("/compute/partitioned/simulate", tags=["Compute"])
    def compute_partitioned_sim(payload: dict[str, Any]) -> dict[str, Any]:
        return run_partitioned_simulation(**payload)

    # --- Phase 5K Collaborative Laboratory Ecosystem ---
    lab_auth = LabAuthManager(store_path / "lab_auth.db")
    lab_protocols = ProtocolRegistry(store_path / "lab_protocols.db")
    lab_reviews = ScientificReviewManager(store_path / "lab_reviews.db")
    lab_notebooks = NotebookManager(repo_root / "notebooks")
    lab_extensions = ExtensionRegistry()

    @v1.post("/lab/auth/register", tags=["Lab"])
    def lab_register(payload: dict[str, Any]) -> dict[str, Any]:
        return lab_auth.register_user(
            str(payload["username"]),
            str(payload["password"]),
            role=LabRole(str(payload.get("role", "researcher"))),
            email=str(payload.get("email", "")),
        )

    @v1.post("/lab/auth/login", tags=["Lab"])
    def lab_login(payload: dict[str, Any]) -> dict[str, Any]:
        return lab_auth.authenticate(str(payload["username"]), str(payload["password"]))

    @v1.get("/lab/protocols/templates", tags=["Lab"])
    def lab_protocol_templates() -> list[dict[str, Any]]:
        return BUILTIN_PROTOCOL_TEMPLATES

    @v1.get("/lab/protocols", tags=["Lab"])
    def lab_list_protocols() -> list[dict[str, Any]]:
        return lab_protocols.list_protocols()

    @v1.post("/lab/protocols", tags=["Lab"])
    def lab_create_protocol(payload: dict[str, Any]) -> dict[str, Any]:
        return lab_protocols.create_protocol(**payload)

    @v1.post("/lab/workflows/execute", tags=["Lab"])
    def lab_execute_workflow(payload: dict[str, Any]) -> dict[str, Any]:
        return execute_workflow_dag(
            nodes=list(payload.get("nodes", [])),
            edges=list(payload.get("edges", [])),
            references_dir=str(ref_path),
        )

    @v1.get("/lab/notebooks", tags=["Lab"])
    def lab_list_notebooks() -> list[dict[str, Any]]:
        return lab_notebooks.list_notebooks()

    @v1.post("/lab/notebooks/run", tags=["Lab"])
    def lab_run_notebook(payload: dict[str, Any]) -> dict[str, Any]:
        return lab_notebooks.run_restricted_template(
            str(payload.get("template_id", "")),
            payload.get("params"),
        )

    @v1.get("/lab/extensions", tags=["Lab"])
    def lab_list_extensions() -> list[dict[str, Any]]:
        return lab_extensions.list_extensions()

    @v1.post("/lab/reviews", tags=["Lab"])
    def lab_submit_review(payload: dict[str, Any]) -> dict[str, Any]:
        return lab_reviews.submit_for_review(
            project_id=str(payload["project_id"]),
            experiment_id=str(payload["experiment_id"]),
            submitter=str(payload.get("submitter", "local_researcher")),
        )

    @v1.post("/lab/reviews/{review_id}/decision", tags=["Lab"])
    def lab_review_decision(review_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return lab_reviews.record_decision(
            review_id,
            reviewer=str(payload.get("reviewer", "reviewer")),
            target_status=ScientificStatus(str(payload["target_status"])),
            comment=str(payload.get("comment", "")),
        )

    @v1.post("/lab/unified-demo", tags=["Lab"])
    def lab_unified_demo() -> dict[str, Any]:
        import tempfile

        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
            return run_unified_research_workflow(td, references_dir=ref_path)

    # --- Phase 5L Benchmarks & Acquisition Manifest ---
    @v1.get("/multispecies/manifest", tags=["MultiSpecies"])
    def multispecies_manifest() -> list[dict[str, Any]]:
        return DATASET_ACQUISITION_MANIFEST

    @v1.get("/benchmarks/competitors", tags=["Benchmarks"])
    def benchmarks_competitors() -> list[dict[str, Any]]:
        return COMPETITOR_CAPABILITY_MATRIX

    @v1.post("/benchmarks/run", tags=["Benchmarks"])
    def benchmarks_run(payload: dict[str, Any] | None = None) -> dict[str, Any]:
        n_rep = int((payload or {}).get("n_repeats", 3))
        return run_scientific_benchmark_suite(n_repeats=n_rep, references_dir=ref_path)

    app.include_router(v1)
    frontend_dir = repo_root / "frontend"
    dist_dir = frontend_dir / "dist"
    if dist_dir.exists():
        @app.get("/", include_in_schema=False)
        @app.get("/anatomy", include_in_schema=False)
        @app.get("/anatomy/", include_in_schema=False)
        def anatomy_ui() -> FileResponse:
            return FileResponse(dist_dir / "index.html")

        assets_dir = dist_dir / "assets"
        if assets_dir.exists():
            app.mount("/anatomy/assets", StaticFiles(directory=str(assets_dir)), name="anatomy_assets")
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="root_assets")

    app.state.neuroos_jobs = jobs
    app.state.neuroos_cache = cache
    return app
