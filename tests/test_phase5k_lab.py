"""Phase 5K targeted, security, concurrency, and unified E2E tests (Tracks Q, P, V)."""

from __future__ import annotations

from pathlib import Path

import pytest

pytestmark = pytest.mark.experimental
from fastapi.testclient import TestClient

from neuroos.api.app import create_app


@pytest.fixture(autouse=True)
def _enable_experimental(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NEUROOS_EXPERIMENTAL", "1")
from neuroos.lab import (
    ArtifactVault,
    ExtensionRegistry,
    LabAuthManager,
    LabRole,
    NotebookManager,
    ProtocolRegistry,
    ScientificReviewManager,
    ScientificStatus,
    execute_workflow_dag,
    run_unified_research_workflow,
    validate_workflow_dag,
)


def test_auth_rbac_org_isolation_and_key_rotation(tmp_path: Path) -> None:
    auth = LabAuthManager(tmp_path / "auth.db")
    alice = auth.register_user("alice", "StrongPass_2026!", role=LabRole.PI)
    bob = auth.register_user("bob", "StrongPass_2026!", role=LabRole.GUEST)

    sess = auth.authenticate("alice", "StrongPass_2026!")
    assert auth.validate_session(sess["token"])["username"] == "alice"
    auth.revoke_session(sess["token"])
    with pytest.raises(PermissionError, match="revoked"):
        auth.validate_session(sess["token"])

    # API key creation + rotation
    k1 = auth.create_api_key(alice["user_id"], label="ci")
    assert auth.authenticate_api_key(k1["api_key"])["username"] == "alice"
    k2 = auth.rotate_api_key(k1["key_id"], alice["user_id"])
    with pytest.raises(PermissionError, match="revoked"):
        auth.authenticate_api_key(k1["api_key"])
    assert auth.authenticate_api_key(k2["api_key"])["username"] == "alice"

    # Organization isolation & RBAC
    org_a = auth.create_organization("OrgA", alice["user_id"])
    org_b = auth.create_organization("OrgB", alice["user_id"])
    auth.add_org_member(org_a["org_id"], bob["user_id"], LabRole.GUEST, actor_user_id=alice["user_id"])
    assert auth.require_permission(bob["user_id"], org_a["org_id"], "read_dataset") == LabRole.GUEST
    with pytest.raises(PermissionError, match="lacks permission"):
        auth.require_permission(bob["user_id"], org_a["org_id"], "run_simulation")
    with pytest.raises(PermissionError, match="not a member"):
        auth.require_permission(bob["user_id"], org_b["org_id"], "read_dataset")


def test_protocols_workflows_vault_review_notebooks_and_extensions(tmp_path: Path) -> None:
    # Protocol versioning
    protos = ProtocolRegistry(tmp_path / "proto.db")
    p1 = protos.create_protocol(
        name="Ablation", template_kind="neural_ablation", dataset_id="fafb", neuron_model="lif",
        sim_settings={"n_neurons": 16}, controls=["base"], interventions=["silencing"],
        statistical_plan="paired", falsification_criteria="no_change", assumptions=["generic"],
    )
    p2 = protos.create_protocol(
        name="Ablation", template_kind="neural_ablation", dataset_id="fafb", neuron_model="lif",
        sim_settings={"n_neurons": 32}, controls=["base"], interventions=["silencing"],
        statistical_plan="paired", falsification_criteria="no_change", assumptions=["generic"],
        protocol_id=p1["protocol_id"],
    )
    assert p1["version"] == 1 and p2["version"] == 2
    assert protos.get_protocol(p1["protocol_id"], 1)["spec"]["sim_settings"]["n_neurons"] == 16

    # Workflow cycle detection + execution
    with pytest.raises(ValueError, match="cycle"):
        validate_workflow_dag(
            [{"id": "a", "kind": "dataset_select"}, {"id": "b", "kind": "biological_sim"}],
            [{"source": "a", "target": "b"}, {"source": "b", "target": "a"}],
        )
    with pytest.raises(PermissionError, match="ALLOWED_WORKFLOW_NODES"):
        validate_workflow_dag([{"id": "x", "kind": "arbitrary_shell"}], [])

    wf = execute_workflow_dag(
        nodes=[
            {"id": "n1", "kind": "dataset_select", "config": {"dataset_id": "fafb"}},
            {"id": "n2", "kind": "biological_sim", "config": {"n_neurons": 16, "duration_ms": 20.0}},
        ],
        edges=[{"source": "n1", "target": "n2"}],
    )
    assert wf["execution_order"] == ["n1", "n2"]

    # Vault cross-org denial + integrity
    vault = ArtifactVault(tmp_path / "vault")
    art = vault.store_artifact(org_id="org-1", project_id="p-1", kind="report", content_bytes=b"hello-science")
    assert vault.verify_integrity(art["artifact_id"], 1, caller_org_id="org-1")["valid"] is True
    with pytest.raises(PermissionError, match="Cross-organization"):
        vault.get_artifact(art["artifact_id"], 1, caller_org_id="org-2")
    assert vault.export_backup_bundle(org_id="org-1")["n_records"] == 1

    # Review anti-promotion gate
    revs = ScientificReviewManager(tmp_path / "rev.db")
    r = revs.submit_for_review(project_id="p-1", experiment_id="exp-1", submitter="alice")
    with pytest.raises(PermissionError, match="CANNOT promote"):
        revs.record_decision(r["review_id"], reviewer="bob", target_status=ScientificStatus.EXPERIMENTALLY_VALIDATED, comment="nope")

    # Notebook restriction & Extension security
    nb_mgr = NotebookManager("notebooks")
    assert len(nb_mgr.list_notebooks()) >= 24
    with pytest.raises(PermissionError, match="Unrestricted Python execution is disabled"):
        nb_mgr.run_restricted_template("arbitrary_exec")

    ext = ExtensionRegistry()
    with pytest.raises(PermissionError, match="auto_execute"):
        ext.register({"id": "bad-ext", "kind": "analysis", "auto_execute": True})


def test_unified_16_step_workflow_and_lab_api(tmp_path: Path) -> None:
    res = run_unified_research_workflow(tmp_path / "unified", references_dir="references")
    assert res["dataset_id"] == "fafb"
    assert res["job_state"] == "COMPLETED"
    assert res["confirmatory_eligible"] is False
    assert res["review_status"] == "internally_reviewed"
    assert len(res["vault_sha256"]) == 64

    app = create_app()
    client = TestClient(app)
    assert client.get("/api/v1/lab/protocols/templates").status_code == 200
    assert len(client.get("/api/v1/lab/notebooks").json()) >= 24
    demo = client.post("/api/v1/lab/unified-demo")
    assert demo.status_code == 200
    assert demo.json()["review_status"] == "internally_reviewed"
