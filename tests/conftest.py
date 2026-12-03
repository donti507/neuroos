"""Shared pytest fixtures pointing read-only to e:/NeuroOS/references."""

from pathlib import Path

import pytest

from neuroos.core.adapters import ChessFlyZipAdapter


@pytest.fixture(scope="session")
def repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def references_dir(repo_root: Path) -> Path:
    return repo_root / "references"


@pytest.fixture(scope="session")
def chessfly_adapter(references_dir: Path) -> ChessFlyZipAdapter:
    return ChessFlyZipAdapter(references_dir)
