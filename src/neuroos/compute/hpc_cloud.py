"""NeuroHPC (SLURM) and NeuroCloud (Remote Worker / Provider Templates) adapters (Tracks G & H)."""

from __future__ import annotations

import hashlib
import hmac
from typing import Any


CLUSTER_PROFILES: dict[str, dict[str, Any]] = {
    "generic_slurm": {
        "partition_cpu": "cpu",
        "partition_gpu": "gpu",
        "gres_gpu": "gpu:1",
        "modules": ["python/3.12", "cuda/12.4"],
        "notes": "Generic SLURM template; verify partition and module names with cluster admins.",
    },
    "pcss_template": {
        "partition_cpu": "plgrid",
        "partition_gpu": "plgrid-gpu-a100",
        "gres_gpu": "gpu:a100:1",
        "modules": ["Python/3.12", "CUDA/12.4"],
        "notes": "Configurable PCSS/PLGrid template; requires authorized user account and verified partition.",
    },
    "wcss_template": {
        "partition_cpu": "bem2-cpu",
        "partition_gpu": "bem2-gpu",
        "gres_gpu": "gpu:1",
        "modules": ["python/3.12", "cuda/12.4"],
        "notes": "Configurable WCSS template; requires authorized user account and verified partition.",
    },
}


class SlurmAdapter:
    """Generates validated SLURM batch scripts without submitting to external clusters unprompted."""

    def generate_script(
        self,
        *,
        job_name: str,
        operation: str,
        config_path: str,
        profile: str = "generic_slurm",
        use_gpu: bool = False,
        cpus_per_task: int = 4,
        mem_gb: int = 16,
        walltime: str = "01:00:00",
        env_mode: str = "venv",
        env_name: str = ".venv",
        array_spec: str | None = None,
        dependency_job_id: str | None = None,
    ) -> dict[str, Any]:
        prof = CLUSTER_PROFILES.get(profile, CLUSTER_PROFILES["generic_slurm"])
        partition = prof["partition_gpu"] if use_gpu else prof["partition_cpu"]
        lines = [
            "#!/bin/bash",
            f"#SBATCH --job-name={job_name}",
            f"#SBATCH --partition={partition}",
            f"#SBATCH --cpus-per-task={cpus_per_task}",
            f"#SBATCH --mem={mem_gb}G",
            f"#SBATCH --time={walltime}",
            f"#SBATCH --output=logs/{job_name}_%j.out",
        ]
        if use_gpu:
            lines.append(f"#SBATCH --gres={prof['gres_gpu']}")
        if array_spec:
            lines.append(f"#SBATCH --array={array_spec}")
        if dependency_job_id:
            lines.append(f"#SBATCH --dependency=afterok:{dependency_job_id}")
        lines.append("")
        for mod in prof["modules"]:
            lines.append(f"module load {mod}")
        if env_mode == "venv":
            lines.append(f"source {env_name}/bin/activate")
        elif env_mode == "conda":
            lines.append(f"conda activate {env_name}")
        elif env_mode == "apptainer":
            lines.append(f"# Run inside Apptainer container: {env_name}")
        lines.append(
            f"python -m neuroos.compute.cli --operation {operation} --config {config_path}"
        )
        script = "\n".join(lines) + "\n"
        return {
            "profile": profile,
            "partition": partition,
            "env_mode": env_mode,
            "submitted": False,
            "verification_status": "script_generated_externally_unverified",
            "script": script,
            "note": prof["notes"],
        }


CLOUD_PROVIDER_TEMPLATES: dict[str, dict[str, Any]] = {
    "linux_gpu": {
        "protocol": "https_json_worker_v1",
        "auth": "bearer_hmac_sha256",
        "status": "opt_in_template",
        "notes": "Self-hosted Linux GPU server running NeuroOS remote worker agent.",
    },
    "aws": {
        "service": "AWS Batch / EC2 GPU",
        "auth": "IAM + worker_token",
        "status": "opt_in_template_untested_external",
        "notes": "Requires explicit authorization; never provisions billable instances automatically.",
    },
    "azure": {
        "service": "Azure ML / Container Apps",
        "auth": "Managed Identity + worker_token",
        "status": "opt_in_template_untested_external",
        "notes": "Requires explicit authorization; never provisions billable instances automatically.",
    },
    "gcp": {
        "service": "Google Cloud Batch / GKE",
        "auth": "Service Account + worker_token",
        "status": "opt_in_template_untested_external",
        "notes": "Requires explicit authorization; never provisions billable instances automatically.",
    },
    "kubernetes": {
        "service": "Kubernetes Job / GPU Operator",
        "auth": "ServiceAccount + worker_token",
        "status": "opt_in_template_untested_external",
        "notes": "Manifest template for lab K8s clusters.",
    },
}


def verify_worker_hmac(secret: str, payload: str, signature_hex: str) -> bool:
    """Verify HMAC-SHA256 authentication signature for remote compute workers."""
    expected = hmac.new(secret.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature_hex.strip().lower())
