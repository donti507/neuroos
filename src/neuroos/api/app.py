"""Versioned FastAPI application (/api/v1) for the six NeuroOS computational modules."""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any

from fastapi import APIRouter, FastAPI, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from neuroos.anatomy import (
    get_anatomy_provenance,
    get_ctsk_path,
    get_dataset_coverage,
    get_neuron_metadata,
    get_region_hierarchy,
    load_anatomy_manifest,
    parse_ctsk_bundle,
)

from neuroos.api.contracts import NeuroOSBackend, SimulationRequest
from neuroos.api.jobs import JobManager, ResultCache, resolve_device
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


def create_app(
    references_dir: str | Path = "references",
    cache_dir: str | Path | None = None,
) -> FastAPI:
    """Create the versioned NeuroOS FastAPI application with OpenAPI docs, caching, and async jobs."""
    ref_path = Path(references_dir)
    repo_root = ref_path.parent if ref_path.name == "references" else Path(".")
    store_path = Path(cache_dir) if cache_dir is not None else (repo_root / ".neuroos_cache")

    backend = NeuroOSBackend(ref_path)
    cache = ResultCache(store_path)
    jobs = JobManager(store_path)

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

    @v1.get("/anatomy/mesh/{version}/{region_code}", tags=["Anatomy"])
    def anatomy_mesh(version: str, region_code: str) -> dict[str, Any]:
        g = backend._load_graph(version)
        cov = get_dataset_coverage(version, g, ref_path)
        raise NotImplementedError(
            f"Surface mesh for {version}/{region_code} ({cov['coordinate_space']}) is not archived locally "
            "and requires an external Virtual Fly Brain (FBbt) / CAVE mesh adapter."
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

    app.include_router(v1)
    frontend_dir = repo_root / "frontend"
    dist_dir = frontend_dir / "dist"
    if dist_dir.exists():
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
