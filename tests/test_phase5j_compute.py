"""Phase 5J targeted & negative validation tests (Tracks B–S)."""

from __future__ import annotations

import hashlib
import hmac
from pathlib import Path

import pandas as pd
import pytest

pytestmark = pytest.mark.experimental
from fastapi.testclient import TestClient

from neuroos.api.app import create_app


@pytest.fixture(autouse=True)
def _enable_experimental(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NEUROOS_EXPERIMENTAL", "1")
from neuroos.compute import (
    BudgetConstraint,
    ComputeMonitor,
    ExecutionBackend,
    JobSpec,
    JobState,
    NeuroBudgetEngine,
    NeuroComputeEngine,
    NeuroScheduler,
    PersistentComputeStore,
    ResourceRequirements,
    ScientificStorageManager,
    SlurmAdapter,
    run_gpu_batched_simulation,
    run_partitioned_simulation,
    verify_worker_hmac,
)


def test_job_lifecycle_idempotency_security_and_recovery(tmp_path: Path) -> None:
    store = PersistentComputeStore(tmp_path / "compute")

    # Negative: arbitrary operation blocked
    with pytest.raises(PermissionError, match="ALLOWED_COMPUTE_OPERATIONS"):
        store.create_job(JobSpec(operation="rm -rf /"))

    # Negative: path traversal blocked
    with pytest.raises(PermissionError, match="Path traversal blocked"):
        store.resolve_safe_artifact_path("../../etc/passwd")

    # Idempotency key deduplication
    spec = JobSpec(operation="biophys_simulate", idempotency_key="idem-1", owner="alice", max_retries=1)
    j1 = store.create_job(spec, actor="alice")
    j2 = store.create_job(spec, actor="alice")
    assert j2["duplicate_prevented"] is True
    assert j1["job_id"] == j2["job_id"]

    # Negative: unauthorized cancellation blocked
    with pytest.raises(PermissionError, match="not authorized"):
        store.cancel_job(j1["job_id"], actor="bob", role="researcher")

    # Checkpoint + crash recovery
    store.transition_job(j1["job_id"], JobState.RUNNING, actor="worker-1")
    ckpt = store.save_checkpoint(j1["job_id"], step=10, payload={"progress": 0.5})
    loaded_ckpt = store.load_latest_checkpoint(j1["job_id"])
    assert loaded_ckpt is not None and loaded_ckpt["sha256"] == ckpt["sha256"]

    recovered = store.recover_stale_running_jobs()
    assert len(recovered) == 1
    assert recovered[0]["state"] == JobState.RETRY_SCHEDULED.value

    # Invalid terminal transition rejected
    store.transition_job(j1["job_id"], JobState.FAILED, actor="test")
    with pytest.raises(ValueError, match="Invalid job transition"):
        store.transition_job(j1["job_id"], JobState.COMPLETED, actor="test")


def test_scheduler_budget_storage_and_hpc_cloud(tmp_path: Path) -> None:
    store = PersistentComputeStore(tmp_path / "compute")
    budget = NeuroBudgetEngine(store, BudgetConstraint(max_cpu_hours=0.5, max_memory_mb=1024.0, max_concurrent_jobs=2))
    sched = NeuroScheduler()

    small = sched.evaluate_job(n_neurons=433, n_edges=16741, duration_ms=50.0)
    assert small["recommended_device"] == "cpu"

    comp = sched.compare_schedulers([
        {"n_neurons": 433, "n_edges": 16741},
        {"n_neurons": 20000, "n_edges": 320000, "batch_size": 4},
    ])
    assert comp["n_workloads"] == 2

    # Budget admission guard
    with pytest.raises(PermissionError, match="exceeds budget max"):
        budget.check_admission(ResourceRequirements(ram_mb=4096.0))
    assert budget.evaluate_proxy_budget_policy(-0.4069)["allocation_strategy"] == "DIRECT_HIGH_FIDELITY_WITHIN_BUDGET"

    # Storage deduplication + multi-format export
    storage = ScientificStorageManager(tmp_path / "storage")
    b1 = storage.store_content_addressed(b"neuroos-test-blob")
    b2 = storage.store_content_addressed(b"neuroos-test-blob")
    assert b1["deduplicated"] is False and b2["deduplicated"] is True
    df = pd.DataFrame({"x": [1, 2], "y": [3.0, 4.0]})
    for fmt in ("csv", "json", "parquet", "arrow", "npz"):
        assert storage.export_table(df, name="tbl", fmt=fmt).exists()

    # SLURM & HMAC worker auth
    slurm = SlurmAdapter().generate_script(
        job_name="test_job", operation="biophys_simulate", config_path="sim.json", profile="pcss_template", use_gpu=True
    )
    assert slurm["submitted"] is False and "#SBATCH --gres=gpu:a100:1" in slurm["script"]
    sig = hmac.new(b"secret", b"payload", hashlib.sha256).hexdigest()
    assert verify_worker_hmac("secret", "payload", sig) is True
    assert verify_worker_hmac("secret", "payload", "bad") is False


def test_distributed_workers_partitioned_equivalence_and_gpu_batch(tmp_path: Path) -> None:
    store = PersistentComputeStore(tmp_path / "compute")
    engine = NeuroComputeEngine(store, max_processes=2)
    try:
        job = engine.submit_and_run(
            JobSpec(
                operation="parameter_sweep",
                backend=ExecutionBackend.DISTRIBUTED_LOCAL_WORKERS,
                payload={
                    "items": [
                        {"operation": "biophys_simulate", "payload": {"n_neurons": 16, "duration_ms": 20.0, "device": "cpu"}},
                        {"operation": "biophys_simulate", "payload": {"n_neurons": 16, "duration_ms": 20.0, "device": "cpu", "seed": 1}},
                    ]
                },
            )
        )
        assert job["state"] == JobState.COMPLETED.value
        assert job["result"]["used_multiprocessing"] is True
        assert job["result"]["n_items"] == 2
    finally:
        engine.shutdown()

    part = run_partitioned_simulation(n_neurons=120, n_partitions=4, duration_ms=40.0, seed=0)
    assert part["exact_equivalence"] is True
    assert part["max_per_neuron_spike_diff"] == 0
    assert part["cross_partition_messages"] > 0

    gpu_csr = run_gpu_batched_simulation(n_neurons=500, batch_size=4, duration_ms=20.0, use_csr=True, precision="float32")
    gpu_coo = run_gpu_batched_simulation(n_neurons=500, batch_size=4, duration_ms=20.0, use_csr=False, precision="float32")
    assert len(gpu_csr["batch_mean_rates_hz"]) == 4
    assert gpu_csr["batch_mean_rates_hz"] == gpu_coo["batch_mean_rates_hz"]


def test_phase5j_compute_api_and_monitor() -> None:
    app = create_app()
    client = TestClient(app)

    mon = client.get("/api/v1/compute/monitor")
    assert mon.status_code == 200
    assert "system" in mon.json() and "gpu" in mon.json()

    sub = client.post(
        "/api/v1/compute/jobs",
        json={
            "operation": "biophys_simulate",
            "backend": "local_sync_cpu",
            "payload": {"n_neurons": 16, "duration_ms": 20.0, "device": "cpu"},
        },
    )
    assert sub.status_code == 200
    assert sub.json()["state"] == "COMPLETED"

    part = client.post("/api/v1/compute/partitioned/simulate", json={"n_neurons": 80, "n_partitions": 2, "duration_ms": 20.0})
    assert part.status_code == 200
    assert part.json()["exact_equivalence"] is True

    slurm = client.post(
        "/api/v1/compute/hpc/slurm-script",
        json={"job_name": "api_test", "operation": "biophys_simulate", "config_path": "cfg.json", "profile": "wcss_template"},
    )
    assert slurm.status_code == 200
    assert slurm.json()["submitted"] is False
