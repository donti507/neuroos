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
        resp = TrustResponse(
            source=req.source,
            target=req.target,
            wiring_map_distance=out["wiring_map_distance"],
            h1_valid=out["h1_valid"],
            m1_z_theta_mean=out["m1_z_theta_mean"],
            m5_regimes=out["m5_regimes"],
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
    if (frontend_dir / "dist").exists():
        @app.get("/anatomy", include_in_schema=False)
        @app.get("/anatomy/", include_in_schema=False)
        def anatomy_ui() -> FileResponse:
            return FileResponse(frontend_dir / "index.html")

        @app.get("/anatomy/style.css", include_in_schema=False)
        def anatomy_css() -> FileResponse:
            return FileResponse(frontend_dir / "src" / "style.css")

        app.mount("/anatomy/dist", StaticFiles(directory=str(frontend_dir / "dist")), name="anatomy_dist")
        three_dir = frontend_dir / "node_modules" / "three"
        if three_dir.exists():
            app.mount("/anatomy/vendor", StaticFiles(directory=str(three_dir)), name="anatomy_vendor")

    app.state.neuroos_jobs = jobs
    app.state.neuroos_cache = cache
    return app
