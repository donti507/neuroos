"""Documented Python SDK client for the NeuroOS REST API (/api/v1)."""

from __future__ import annotations

from typing import Any

import httpx


class NeuroOSClient:
    """Synchronous Python client for local or laboratory-server NeuroOS deployments."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8000",
        *,
        api_token: str | None = None,
        timeout: float = 120.0,
        app: Any | None = None,
    ) -> None:
        headers = {"Authorization": f"Bearer {api_token}"} if api_token else {}
        if app is not None:
            from fastapi.testclient import TestClient

            self._client: Any = TestClient(app, headers=headers)
        else:
            self._client = httpx.Client(base_url=base_url.rstrip("/"), headers=headers, timeout=timeout, trust_env=False)

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> NeuroOSClient:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def _req(self, method: str, path: str, **kwargs: Any) -> Any:
        resp = self._client.request(method, path, **kwargs)
        resp.raise_for_status()
        if resp.headers.get("content-type", "").startswith("application/json"):
            return resp.json()
        return resp.text

    def health(self) -> dict[str, Any]:
        return self._req("GET", "/api/v1/health")

    def list_datasets(self) -> list[dict[str, Any]]:
        return self._req("GET", "/api/v1/datasets")

    def get_dataset(self, version: str) -> dict[str, Any]:
        return self._req("GET", f"/api/v1/datasets/{version}")

    def list_meshes(self, version: str) -> dict[str, Any]:
        return self._req("GET", f"/api/v1/anatomy/meshes/{version}")

    def get_mesh(self, version: str, region_code: str) -> dict[str, Any]:
        return self._req("GET", f"/api/v1/anatomy/mesh/{version}/{region_code}")

    def simulate(
        self,
        version: str = "fafb",
        *,
        steps: int = 40,
        scale: float = 1.0,
        seed: int = 0,
        n_headings: int = 16,
        target_version: str | None = None,
        device: str = "auto",
        include_trajectory: bool = False,
    ) -> dict[str, Any]:
        return self._req(
            "POST",
            "/api/v1/twin/simulate",
            json={
                "version": version,
                "target_version": target_version,
                "steps": steps,
                "scale": scale,
                "seed": seed,
                "n_headings": n_headings,
                "device": device,
                "include_trajectory": include_trajectory,
            },
        )

    def run_sweep(
        self,
        *,
        versions: list[str],
        scales: list[float],
        seeds: list[int],
        steps: int = 40,
        n_headings: int = 16,
        device: str = "auto",
        max_budget_runs: int = 24,
    ) -> dict[str, Any]:
        return self._req(
            "POST",
            "/api/v1/experiments/sweep",
            json={
                "versions": versions,
                "scales": scales,
                "seeds": seeds,
                "steps": steps,
                "n_headings": n_headings,
                "device": device,
                "max_budget_runs": max_budget_runs,
            },
        )

    def analyze_trust(
        self,
        source: str = "fafb",
        target: str = "mcns",
        *,
        s: float = 0.02,
        include_diagnostics: bool = False,
    ) -> dict[str, Any]:
        return self._req(
            "POST",
            "/api/v1/trust/analyze",
            json={"source": source, "target": target, "s": s, "include_diagnostics": include_diagnostics},
        )

    def intervene(
        self,
        version: str = "fafb",
        *,
        target_prefix: str = "Delta7",
        steps: int = 40,
        n_headings: int = 16,
        n_random_controls: int = 1,
    ) -> dict[str, Any]:
        return self._req(
            "POST",
            "/api/v1/causal/intervene",
            json={
                "version": version,
                "target_prefix": target_prefix,
                "steps": steps,
                "n_headings": n_headings,
                "n_random_controls": n_random_controls,
            },
        )

    def prioritize_proofreading(
        self,
        version: str = "fafb",
        *,
        release_b: str | None = "fafb_buhmann",
        n_headings: int = 16,
    ) -> dict[str, Any]:
        return self._req(
            "POST",
            "/api/v1/proof/prioritize",
            json={"version": version, "release_b": release_b, "n_headings": n_headings},
        )

    def design_experiment(self, candidates: list[dict[str, Any]]) -> dict[str, Any]:
        return self._req("POST", "/api/v1/experiment/design", json={"candidates": candidates})

    def experiment_stats(
        self,
        *,
        fly_effects: list[float],
        tost_diffs: list[float] | None = None,
        margin: float = 15.0,
    ) -> dict[str, Any]:
        return self._req(
            "POST",
            "/api/v1/experiment/stats",
            json={"fly_effects": fly_effects, "tost_diffs": tost_diffs or [], "margin": margin},
        )

    def verify_reproduction(self) -> dict[str, Any]:
        return self._req("POST", "/api/v1/reproduce/verify")

    def export_reproduce_script(self, version: str = "fafb", steps: int = 40, seed: int = 0) -> str:
        return self._req("GET", f"/api/v1/reproduce/export-script?version={version}&steps={steps}&seed={seed}")

    def submit_job(self, module: str, payload: dict[str, Any]) -> dict[str, Any]:
        return self._req("POST", "/api/v1/jobs", json={"module": module, "payload": payload})

    def get_job(self, job_id: str) -> dict[str, Any]:
        return self._req("GET", f"/api/v1/jobs/{job_id}")

    def cancel_job(self, job_id: str) -> dict[str, Any]:
        return self._req("DELETE", f"/api/v1/jobs/{job_id}")

    def list_projects(self, *, search: str = "", tag: str = "") -> list[dict[str, Any]]:
        return self._req("GET", "/api/v1/projects", params={"search": search, "tag": tag})

    def create_project(self, name: str, *, description: str = "", tags: list[str] | None = None) -> dict[str, Any]:
        return self._req("POST", "/api/v1/projects", json={"name": name, "description": description, "tags": tags or []})

    def export_project(self, project_id: str) -> dict[str, Any]:
        return self._req("GET", f"/api/v1/projects/{project_id}/export")

    def import_project(self, bundle: dict[str, Any]) -> dict[str, Any]:
        return self._req("POST", "/api/v1/projects/import", json=bundle)

    def run_demo(self, demo_id: str) -> dict[str, Any]:
        return self._req("POST", f"/api/v1/demos/{demo_id}")

    def whole_brain_stats(self) -> dict[str, Any]:
        return self._req("GET", "/api/v1/whole-brain/stats")

    def whole_brain_neuropils(self, limit: int = 100) -> list[dict[str, Any]]:
        return self._req("GET", "/api/v1/whole-brain/neuropils", params={"limit": limit})

    def search_whole_brain(
        self,
        *,
        q: str = "",
        neuropil: str = "",
        simulation_supported_only: bool = False,
        limit: int = 50,
        offset: int = 0,
    ) -> dict[str, Any]:
        return self._req(
            "GET",
            "/api/v1/whole-brain/neurons",
            params={
                "q": q,
                "neuropil": neuropil,
                "simulation_supported_only": simulation_supported_only,
                "limit": limit,
                "offset": offset,
            },
        )

    def get_partners(self, version: str, node_ref: str | int, *, direction: str = "both", min_weight: float = 1.0) -> dict[str, Any]:
        return self._req("GET", f"/api/v1/circuits/{version}/partners/{node_ref}", params={"direction": direction, "min_weight": min_weight})

    def find_pathways(self, version: str, source: str | int, target: str | int, *, max_hops: int = 3, min_weight: float = 1.0) -> dict[str, Any]:
        return self._req(
            "POST",
            f"/api/v1/circuits/{version}/pathways",
            json={"source": source, "target": target, "max_hops": max_hops, "min_weight": min_weight},
        )

    def extract_subnetwork(self, version: str, seed_refs: list[str | int], *, hops: int = 1, min_weight: float = 5.0) -> dict[str, Any]:
        return self._req(
            "POST",
            f"/api/v1/circuits/{version}/subnetwork",
            json={"seed_refs": seed_refs, "hops": hops, "min_weight": min_weight},
        )

    def biophys_simulate(self, **config_kwargs: Any) -> dict[str, Any]:
        return self._req("POST", "/api/v1/biophys/simulate", json=config_kwargs)

    def biophys_voltage_clamp(self, *, v_hold_mv: float = -65.0, v_step_mv: float = -20.0, duration_ms: float = 100.0) -> dict[str, Any]:
        return self._req(
            "POST",
            "/api/v1/biophys/voltage-clamp",
            json={"v_hold_mv": v_hold_mv, "v_step_mv": v_step_mv, "duration_ms": duration_ms},
        )

    def biophys_fi_curve(self, *, config: dict[str, Any] | None = None, amplitudes_na: list[float] | None = None) -> dict[str, Any]:
        return self._req(
            "POST",
            "/api/v1/biophys/fi-curve",
            json={"config": config or {}, "amplitudes_na": amplitudes_na or [0.5, 1.0, 1.5, 2.0, 2.5, 3.0]},
        )

    def biophys_perturb(self, *, kind: str = "silencing", target_indices: list[int] | None = None, config: dict[str, Any] | None = None, magnitude: float = 0.5) -> dict[str, Any]:
        return self._req(
            "POST",
            "/api/v1/biophys/perturb",
            json={"kind": kind, "target_indices": target_indices or [0, 1, 2], "config": config or {}, "magnitude": magnitude},
        )

    def biophys_plasticity(self, **kwargs: Any) -> dict[str, Any]:
        return self._req("POST", "/api/v1/biophys/plasticity", json=kwargs)

    def biophys_dynamics(self, **config_kwargs: Any) -> dict[str, Any]:
        return self._req("POST", "/api/v1/biophys/dynamics", json=config_kwargs)

    def biophys_closed_loop(self, **kwargs: Any) -> dict[str, Any]:
        return self._req("POST", "/api/v1/biophys/closed-loop", json=kwargs)

    def ai_query(self, prompt: str, *, provider: str = "deterministic", approved_tools: bool = False) -> dict[str, Any]:
        return self._req("POST", "/api/v1/ai/query", json={"prompt": prompt, "provider": provider, "approved_tools": approved_tools})

    def ai_hypotheses(self, domain: str = "") -> dict[str, Any]:
        return self._req("GET", "/api/v1/ai/hypotheses", params={"domain": domain})

    def ai_fit(self, **kwargs: Any) -> dict[str, Any]:
        return self._req("POST", "/api/v1/ai/fit", json=kwargs)

    def ai_predict(self, **kwargs: Any) -> dict[str, Any]:
        return self._req("POST", "/api/v1/ai/predict", json=kwargs)

    def ai_discover(self, **kwargs: Any) -> dict[str, Any]:
        return self._req("POST", "/api/v1/ai/discover", json=kwargs)

    def ai_optimize(self, **kwargs: Any) -> dict[str, Any]:
        return self._req("POST", "/api/v1/ai/optimize", json=kwargs)

    def ai_schedule(self, **kwargs: Any) -> dict[str, Any]:
        return self._req("POST", "/api/v1/ai/schedule", json=kwargs)

    def multispecies_datasets(self) -> list[dict[str, Any]]:
        return self._req("GET", "/api/v1/multispecies/datasets")

    def multispecies_capabilities(self) -> list[dict[str, Any]]:
        return self._req("GET", "/api/v1/multispecies/capabilities")

    def multispecies_summary(self, dataset_id: str, *, max_nodes: int | None = None) -> dict[str, Any]:
        params = {"max_nodes": max_nodes} if max_nodes is not None else None
        return self._req("GET", f"/api/v1/multispecies/datasets/{dataset_id}/summary", params=params)

    def multispecies_compare(self, dataset_ids: list[str], *, allow_cross_modality: bool = False) -> dict[str, Any]:
        return self._req("POST", "/api/v1/multispecies/compare", json={"dataset_ids": dataset_ids, "allow_cross_modality": allow_cross_modality})

    def multispecies_analogy(self, dataset_a: str, dataset_b: str, *, circuit_role: str = "navigation") -> dict[str, Any]:
        return self._req("POST", "/api/v1/multispecies/analogy", json={"dataset_a": dataset_a, "dataset_b": dataset_b, "circuit_role": circuit_role})

    def multispecies_simulate(self, dataset_id: str, **kwargs: Any) -> dict[str, Any]:
        return self._req("POST", "/api/v1/multispecies/simulate", json={"dataset_id": dataset_id, **kwargs})

    def multispecies_ai_query(self, query: str, dataset_ids: list[str], *, target_species: str | None = None) -> dict[str, Any]:
        return self._req("POST", "/api/v1/multispecies/ai-query", json={"query": query, "dataset_ids": dataset_ids, "target_species": target_species})

    def compute_monitor(self) -> dict[str, Any]:
        return self._req("GET", "/api/v1/compute/monitor")

    def compute_submit_job(self, **spec_kwargs: Any) -> dict[str, Any]:
        return self._req("POST", "/api/v1/compute/jobs", json=spec_kwargs)

    def compute_get_job(self, job_id: str) -> dict[str, Any]:
        return self._req("GET", f"/api/v1/compute/jobs/{job_id}")

    def compute_cancel_job(self, job_id: str, *, actor: str = "local_researcher", role: str = "researcher") -> dict[str, Any]:
        return self._req("DELETE", f"/api/v1/compute/jobs/{job_id}", params={"actor": actor, "role": role})

    def compute_schedule(self, **kwargs: Any) -> dict[str, Any]:
        return self._req("POST", "/api/v1/compute/schedule", json=kwargs)

    def compute_budget(self) -> dict[str, Any]:
        return self._req("GET", "/api/v1/compute/budget")

    def compute_slurm_script(self, **kwargs: Any) -> dict[str, Any]:
        return self._req("POST", "/api/v1/compute/hpc/slurm-script", json=kwargs)

    def lab_protocol_templates(self) -> list[dict[str, Any]]:
        return self._req("GET", "/api/v1/lab/protocols/templates")

    def lab_execute_workflow(self, nodes: list[dict[str, Any]], edges: list[dict[str, str]]) -> dict[str, Any]:
        return self._req("POST", "/api/v1/lab/workflows/execute", json={"nodes": nodes, "edges": edges})

    def lab_list_notebooks(self) -> list[dict[str, Any]]:
        return self._req("GET", "/api/v1/lab/notebooks")

    def lab_list_extensions(self) -> list[dict[str, Any]]:
        return self._req("GET", "/api/v1/lab/extensions")

    def lab_unified_demo(self) -> dict[str, Any]:
        return self._req("POST", "/api/v1/lab/unified-demo")
