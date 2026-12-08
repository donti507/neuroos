"""External dataset and platform adapters (read-only ChessFly, local CSV/Parquet, NWB/DANDI, future ABCs)."""

from __future__ import annotations

import hashlib
import io
import json
import re
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any
from zipfile import ZipFile

import numpy as np
import pandas as pd
import scipy.sparse as sp

from neuroos.core.contracts import CircuitParams, ConnectomeGraph, EpistemicStatus

VERSION_METADATA: dict[str, dict[str, Any]] = {
    "mcns": {"fly_id": "mcns", "pipeline": "FlyWire Codex", "detector": "FlyEM", "threshold": 5, "release": "v1.0"},
    "mcns_neuprint": {"fly_id": "mcns", "pipeline": "neuPrint", "detector": "FlyEM", "threshold": 3, "release": "v1.0"},
    "mcns_v09": {"fly_id": "mcns", "pipeline": "FlyWire Codex", "detector": "FlyEM", "threshold": 5, "release": "v0.9"},
    "hemibrain": {"fly_id": "hemibrain", "pipeline": "neuPrint", "detector": "FlyEM", "threshold": 3, "release": "v1.2.1"},
    "fafb": {"fly_id": "fafb", "pipeline": "FlyWire Codex", "detector": "Princeton", "threshold": 5, "release": "v783"},
    "fafb_unfiltered": {"fly_id": "fafb", "pipeline": "FlyWire Codex (unfiltered)", "detector": "Princeton", "threshold": 3, "release": "v783"},
    "fafb_buhmann": {"fly_id": "fafb", "pipeline": "FlyWire Codex", "detector": "Buhmann", "threshold": 3, "release": "v783"},
    "banc": {"fly_id": "banc", "pipeline": "FlyWire Codex", "detector": "BANC", "threshold": 3, "release": "v888"},
    "banc_v626": {"fly_id": "banc", "pipeline": "FlyWire Codex", "detector": "BANC", "threshold": 3, "release": "v626"},
}

BASE_FLY = {
    "mcns_neuprint": "mcns",
    "mcns_v09": "mcns",
    "fafb_unfiltered": "fafb",
    "fafb_buhmann": "fafb",
    "banc_v626": "banc",
}


class ConnectomeAdapter(ABC):
    """Abstract interface for loading connectomes (FlyWire, BANC, neuPrint, local archives)."""

    @abstractmethod
    def load_graph(self, version: str) -> ConnectomeGraph:
        """Load a standardized ConnectomeGraph."""


class PhysiologyAdapter(ABC):
    """Abstract interface for DANDI / PyNWB neural recording ingestion."""

    @abstractmethod
    def load_bump_timeseries(self, source_uri: str, fly_id: str) -> dict[str, np.ndarray]:
        """Load bump phase and behavioral kinematics."""


class AgentToolAdapter(ABC):
    """Abstract interface for external scientific agent ecosystems (e.g., Stanford Biomni)."""

    @abstractmethod
    def describe_tools(self) -> list[dict[str, Any]]:
        """Return JSON-schema tool specifications."""


def _read_tabular(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Missing tabular dataset: {path}")
    suffixes = "".join(path.suffixes).lower()
    if suffixes.endswith(".parquet"):
        try:
            return pd.read_parquet(path)
        except ImportError as exc:
            raise ImportError(
                "Reading .parquet files requires 'pyarrow' or 'fastparquet' to be installed."
            ) from exc
    return pd.read_csv(path)


class LocalTableConnectomeAdapter(ConnectomeAdapter):
    """Reusable adapter loading connectomes from local CSV, CSV.GZ, or Parquet files."""

    def __init__(
        self,
        neurons_path: str | Path,
        connections_path: str | Path,
        *,
        fly_id: str = "custom_fly",
        pipeline: str = "local_table",
        detector: str = "unknown",
        threshold: int = 3,
        release: str = "local",
        id_col: str = "bodyId",
        type_col: str = "type",
        pre_col: str = "pre_root_id",
        post_col: str = "post_root_id",
        weight_col: str = "syn_count",
        inhibitory_prefixes: tuple[str, ...] = ("Delta7", "ER"),
    ) -> None:
        self.neurons_path = Path(neurons_path)
        self.connections_path = Path(connections_path)
        self.fly_id = fly_id
        self.pipeline = pipeline
        self.detector = detector
        self.threshold = threshold
        self.release = release
        self.id_col = id_col
        self.type_col = type_col
        self.pre_col = pre_col
        self.post_col = post_col
        self.weight_col = weight_col
        self.inhibitory_prefixes = inhibitory_prefixes

    def load_graph(self, version: str = "local") -> ConnectomeGraph:
        neurons_raw = _read_tabular(self.neurons_path)
        conns_raw = _read_tabular(self.connections_path)

        neurons = neurons_raw.rename(columns={self.id_col: "bodyId", self.type_col: "type"}).copy()
        neurons = neurons.sort_values(["type", "bodyId"]).reset_index(drop=True)
        id_to_idx = {bid: i for i, bid in enumerate(neurons["bodyId"])}
        valid_ids = set(id_to_idx)

        c = conns_raw.rename(
            columns={self.pre_col: "pre", self.post_col: "post", self.weight_col: "syn_count"}
        )
        c = c[c["pre"].isin(valid_ids) & c["post"].isin(valid_ids)]
        c = c.groupby(["pre", "post"], as_index=False)["syn_count"].sum()
        c = c[(c["syn_count"] >= self.threshold) & (c["pre"] != c["post"])]

        n = len(neurons)
        rows = c["pre"].map(id_to_idx).to_numpy(dtype=np.int64)
        cols = c["post"].map(id_to_idx).to_numpy(dtype=np.int64)
        vals = c["syn_count"].to_numpy(dtype=np.float64)
        adj = sp.coo_matrix((vals, (rows, cols)), shape=(n, n)).tocsr()

        signs = np.where(neurons["type"].astype(str).str.startswith(self.inhibitory_prefixes), -1.0, 1.0)
        digest = hashlib.sha256(adj.data.tobytes() + adj.indices.tobytes() + adj.indptr.tobytes()).hexdigest()[:16]

        return ConnectomeGraph(
            version=version,
            fly_id=self.fly_id,
            pipeline=self.pipeline,
            detector=self.detector,
            threshold=self.threshold,
            release=self.release,
            neurons=neurons,
            adjacency=adj,
            signs=signs,
            checksum=digest,
        )


class NWBPhysiologyAdapter(PhysiologyAdapter):
    """Reusable adapter for local NWB (PyNWB) bump-phase / imaging recordings."""

    def load_bump_timeseries(self, source_uri: str, fly_id: str) -> dict[str, np.ndarray]:
        nwb_path = Path(source_uri)
        if not nwb_path.exists():
            raise FileNotFoundError(f"NWB file not found: {nwb_path}")
        try:
            from pynwb import NWBHDF5IO
        except ImportError as exc:
            raise ImportError(
                "Reading NWB recordings requires 'pynwb' to be installed (pip install pynwb)."
            ) from exc

        with NWBHDF5IO(str(nwb_path), "r") as io_handle:
            nwb = io_handle.read()
            if "processing" not in dir(nwb) or not nwb.processing:
                raise KeyError(f"No processing modules found in NWB file: {nwb_path}")
            # Extract first available RoiResponseSeries or TimeSeries without fabricating values
            for mod in nwb.processing.values():
                for iface in mod.data_interfaces.values():
                    if hasattr(iface, "roi_response_series") and iface.roi_response_series:
                        series = next(iter(iface.roi_response_series.values()))
                        return {
                            "data": np.asarray(series.data[:], dtype=np.float64),
                            "timestamps": np.asarray(series.timestamps[:] if series.timestamps is not None else np.arange(len(series.data)) / float(series.rate), dtype=np.float64),
                            "fly_id": np.array([fly_id]),
                        }
            raise KeyError(f"No RoiResponseSeries found in NWB file: {nwb_path}")


class FlyWireCodexAdapter(ConnectomeAdapter):
    """Placeholder adapter for live FlyWire Codex API integration."""

    def load_graph(self, version: str) -> ConnectomeGraph:
        raise NotImplementedError("Live FlyWire Codex API adapter requires external network credentials.")


class BANCAdapter(ConnectomeAdapter):
    """Placeholder adapter for live BANC API integration."""

    def load_graph(self, version: str) -> ConnectomeGraph:
        raise NotImplementedError("Live BANC API adapter requires external network credentials.")


class NeuPrintAdapter(ConnectomeAdapter):
    """Placeholder adapter for live Janelia neuPrint API integration."""

    def load_graph(self, version: str) -> ConnectomeGraph:
        raise NotImplementedError("Live neuPrint API adapter requires NEUPRINT_APPLICATION_CREDENTIALS.")


class DANDIAdapter(PhysiologyAdapter):
    """Adapter for DANDI Archive streaming via optional 'dandi' and 'pynwb' packages."""

    def load_bump_timeseries(self, source_uri: str, fly_id: str) -> dict[str, np.ndarray]:
        try:
            import dandi  # noqa: F401
            import pynwb  # noqa: F401
        except ImportError as exc:
            raise NotImplementedError(
                "Live DANDI/PyNWB streaming requires optional 'dandi' and 'pynwb' packages."
            ) from exc
        raise NotImplementedError("Remote DANDI streaming requires an active DANDI API session and asset URL.")


class ChessFlyZipAdapter(ConnectomeAdapter):
    """Read-only adapter loading the archived ChessFly connectomes, maps, and Stage 4d parameters."""

    def __init__(self, references_dir: str | Path) -> None:
        self.references_dir = Path(references_dir)
        self.zip_path = self.references_dir / "chessfly" / "new_study" / "networks" / "hd_networks_all.zip"
        self.params_path = self.references_dir / "chessfly" / "new_study" / "results_v3" / "stage4d_params.npz"
        self.ct_public_dir = self.references_dir / "connectometwin_public"
        self.ct_reference_path = self.ct_public_dir / "reference.json"

    def load_graph(self, version: str) -> ConnectomeGraph:
        if not self.zip_path.exists():
            raise FileNotFoundError(f"Missing reference archive: {self.zip_path}")
        meta = VERSION_METADATA.get(version)
        if meta is None:
            raise KeyError(f"Unknown connectome version: {version}")

        prefix = f"networks/{version}"
        with ZipFile(self.zip_path) as zf:
            neurons_df = pd.read_csv(io.BytesIO(zf.read(f"{prefix}/subnetwork_neurons.csv")))
            nt_df = pd.read_csv(io.BytesIO(zf.read(f"{prefix}/subnetwork_nt.csv"))).sort_values("index")
            adj_bytes = zf.read(f"{prefix}/subnetwork_adjacency.npz")
            adj = sp.load_npz(io.BytesIO(adj_bytes)).tocsr()

        checksum = hashlib.sha256(adj_bytes).hexdigest()[:16]
        return ConnectomeGraph(
            version=version,
            fly_id=meta["fly_id"],
            pipeline=meta["pipeline"],
            detector=meta["detector"],
            threshold=meta["threshold"],
            release=meta["release"],
            neurons=neurons_df,
            adjacency=adj,
            signs=nt_df["sign"].to_numpy(dtype=np.float64),
            checksum=checksum,
        )

    def load_transplant_map(self, source: str, target: str) -> np.ndarray:
        """Load 1-to-1 target->source neuron index map (len == n_tgt, values < n_src) for `transplant_params`."""
        src_base = BASE_FLY.get(source, source)
        tgt_base = BASE_FLY.get(target, target)
        if src_base == tgt_base:
            g = self.load_graph(target)
            return np.arange(g.n_neurons, dtype=np.int64)
        with ZipFile(self.zip_path) as zf:
            raw = io.BytesIO(zf.read("networks/transplant_maps.npz"))
        with np.load(raw, allow_pickle=False) as arc:
            key = f"{src_base}__{tgt_base}"
            if key not in arc:
                raise KeyError(f"Transplant map not found: {key}")
            return arc[key].astype(np.int64)

    def load_target_in_source_order(self, source: str, target: str) -> np.ndarray:
        """Load 1-to-1 source->target index map (len == n_src, values < n_tgt) so `W_tgt[np.ix_(m, m)]` aligns with `W_src`."""
        return self.load_transplant_map(target, source)

    def load_stage4d_params(self, version: str, seed: int = 0, noise_level: float = 0.0) -> CircuitParams:
        """Load trained Stage 4d parameters for a given version, seed, and noise level."""
        if not self.params_path.exists():
            raise FileNotFoundError(f"Missing Stage 4d params: {self.params_path}")
        graph = self.load_graph(version)
        n = graph.n_neurons
        with np.load(self.params_path, allow_pickle=False) as arc:
            conds = [str(c).split("|") for c in arc["conds"]]
            matches = [
                i for i, (v, _, s, lv) in enumerate(conds)
                if v == version and int(s) == seed and np.isclose(float(lv), noise_level)
            ]
            if not matches:
                raise KeyError(f"No Stage 4d network for {version}|seed={seed}|level={noise_level}")
            if len(matches) > 1:
                raise ValueError(f"Ambiguous Stage 4d match ({len(matches)} entries) for {version}|seed={seed}|level={noise_level}")
            idx = matches[0]
            return CircuitParams(
                source_version=version,
                gain_type=conds[idx][1],
                seed=seed,
                noise_level=noise_level,
                g=arc["g_neuron"][idx, :n].astype(np.float64),
                Wc=arc["Wc"][idx, :, :n].astype(np.float64),
                bc=arc["bc"][idx, :n].astype(np.float64),
                bv=arc["bv"][idx, :n].astype(np.float64),
                R=arc["R"][idx, :n, :].astype(np.float64),
                r=arc["r"][idx].astype(np.float64),
                epistemic_tag=EpistemicStatus.EXPLORATORY,
            )

    def verify_connectometwin_file(self, filename: str) -> Path:
        """Verify `filename` in `references/connectometwin_public/` against `SHA256SUMS.txt`."""
        manifest_path = self.ct_public_dir / "SHA256SUMS.txt"
        if not manifest_path.is_file():
            raise FileNotFoundError(f"Missing ConnectomeTwin SHA-256 manifest: {manifest_path}")
        expected_by_name: dict[str, str] = {}
        for line in manifest_path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if not stripped:
                continue
            digest, rel_path = stripped.split(None, 1)
            expected_by_name[Path(rel_path).name] = digest
        if filename not in expected_by_name:
            raise KeyError(f"File {filename!r} not listed in {manifest_path}")
        target = self.ct_public_dir / filename
        if not target.is_file():
            raise FileNotFoundError(f"Missing ConnectomeTwin reference file: {target}")
        actual = hashlib.sha256(target.read_bytes()).hexdigest()
        if actual != expected_by_name[filename]:
            raise ValueError(
                f"SHA-256 mismatch for {target}: expected {expected_by_name[filename]}, got {actual}"
            )
        return target

    def load_connectometwin_json(self, version: str) -> dict[str, Any]:
        """Load ConnectomeTwin exported JSON for exact numerical parity tests."""
        path = self.verify_connectometwin_file(f"{version}.json")
        return json.loads(path.read_text(encoding="utf-8"))

    def load_connectometwin_reference(self) -> dict[str, Any]:
        path = self.verify_connectometwin_file("reference.json")
        return json.loads(path.read_text(encoding="utf-8"))


def family_of(cell_type: str) -> str:
    """Collapse fine cell-type string into compass family."""
    t = str(cell_type)
    for pat, fam in (
        (r"^PEN_a", "PEN_a"),
        (r"^PEN_b", "PEN_b"),
        (r"^EPGt", "EPGt"),
        (r"^EPG", "EPG"),
        (r"^PEG", "PEG"),
        (r"^Delta7", "Delta7"),
    ):
        if re.match(pat, t):
            return fam
    m = re.match(r"^(ER\d[a-z]?)", t)
    return m.group(1) if m else t
