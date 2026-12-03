"""Tests for neuroos.core contracts and read-only ChessFlyZipAdapter."""

import pytest

from neuroos.core.adapters import DANDIAdapter, FlyWireCodexAdapter, family_of
from neuroos.core.contracts import EpistemicStatus


def test_load_connectomes_and_metadata(chessfly_adapter):
    fafb = chessfly_adapter.load_graph("fafb")
    mcns = chessfly_adapter.load_graph("mcns")
    banc = chessfly_adapter.load_graph("banc")
    assert fafb.n_neurons == 433
    assert fafb.n_edges == 16741
    assert fafb.threshold == 5
    assert mcns.n_neurons == 434
    assert banc.n_neurons == 419
    assert len(fafb.checksum) == 16


def test_external_adapters_raise_explicitly():
    with pytest.raises(NotImplementedError):
        FlyWireCodexAdapter().load_graph("fafb")
    with pytest.raises(NotImplementedError):
        DANDIAdapter().load_bump_timeseries("dandi://000289", "fly1")


def test_family_and_epistemic_enum():
    assert family_of("PEN_a/PEN1") == "PEN_a"
    assert family_of("EPGt") == "EPGt"
    assert EpistemicStatus.IN_SILICO_CAUSAL.value == "IN_SILICO_CAUSAL"
