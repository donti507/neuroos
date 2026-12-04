"""NeuroOS Phase 5K Collaborative Research & Laboratory Ecosystem Package."""

from neuroos.lab.auth import (
    LabAuthManager,
    LabRole,
    OIDCProviderInterface,
    ROLE_PERMISSIONS,
    UnconfiguredOIDCProvider,
)
from neuroos.lab.ecosystem import (
    ExtensionRegistry,
    NotebookManager,
    ReportGenerator,
    run_unified_research_workflow,
)
from neuroos.lab.protocols import BUILTIN_PROTOCOL_TEMPLATES, ProtocolRegistry
from neuroos.lab.vault_review import ArtifactVault, ScientificReviewManager, ScientificStatus
from neuroos.lab.workflows import ALLOWED_WORKFLOW_NODES, execute_workflow_dag, validate_workflow_dag

__all__ = [
    "ALLOWED_WORKFLOW_NODES",
    "ArtifactVault",
    "BUILTIN_PROTOCOL_TEMPLATES",
    "ExtensionRegistry",
    "LabAuthManager",
    "LabRole",
    "NotebookManager",
    "OIDCProviderInterface",
    "ProtocolRegistry",
    "ROLE_PERMISSIONS",
    "ReportGenerator",
    "ScientificReviewManager",
    "ScientificStatus",
    "UnconfiguredOIDCProvider",
    "execute_workflow_dag",
    "run_unified_research_workflow",
    "validate_workflow_dag",
]
