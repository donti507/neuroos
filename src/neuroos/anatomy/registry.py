"""Dataset-specific anatomical registry, FBbt neuropil hierarchy, and strict provenance."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from neuroos.anatomy.ctsk import get_ctsk_path, load_anatomy_manifest, parse_ctsk_bundle
from neuroos.core.contracts import ConnectomeGraph, EpistemicStatus

# Virtual Fly Brain (FBbt) hierarchical neuropil taxonomy
FBBT_REGION_TREE: dict[str, Any] = {
    "id": "FBbt:00003624",
    "code": "WB",
    "name": "Adult Brain (Whole Brain)",
    "children": [
        {
            "id": "FBbt:00003668",
            "code": "CX",
            "name": "Central Complex",
            "children": [
                {"id": "FBbt:00003678", "code": "EB", "name": "Ellipsoid Body", "families": ["EPG", "EPGt", "ER", "PEN_a", "PEN_b", "PEG"]},
                {"id": "FBbt:00003669", "code": "PB", "name": "Protocerebral Bridge", "families": ["EPG", "PEN_a", "PEN_b", "PEG", "Delta7"]},
                {"id": "FBbt:00003679", "code": "FB", "name": "Fan-Shaped Body", "families": ["PEG"]},
                {"id": "FBbt:00003680", "code": "NO", "name": "Noduli", "families": ["PEN_a", "PEN_b"]},
            ],
        },
        {
            "id": "FBbt:00005801",
            "code": "MB",
            "name": "Mushroom Body",
            "children": [
                {"id": "FBbt:00003685", "code": "CA", "name": "Calyx"},
                {"id": "FBbt:00003686", "code": "PED", "name": "Pedunculus"},
                {"id": "FBbt:00003687", "code": "MB_L", "name": "Alpha / Beta / Gamma Lobes"},
            ],
        },
        {"id": "FBbt:00007401", "code": "AL", "name": "Antennal Lobe"},
        {"id": "FBbt:00007053", "code": "LH", "name": "Lateral Horn"},
        {"id": "FBbt:00003701", "code": "OL", "name": "Optic Lobe"},
    ],
}

_FAFB_SPECS = {
    "coordinate_space": "FAFB14",
    "native_units": "nm",
    "render_units": "um",
    "has_skeletons": True,
    "skeleton_format": "CTSK0001",
    "has_neuropil_meshes": False,
    "has_synapse_coords": False,
    "has_microscopy": False,
    "license": "CC BY 4.0 (Schlegel & Jefferis 2024, Zenodo 10.5281/zenodo.10877326; FlyWire Dorkenwald et al. 2024)",
    "registration_transform": "Native FAFB14 nm -> um (/1000); external bridge to JRC2018F via navis-flybrains",
    "missing_data_notes": [
        "Whole-brain & neuropil surface meshes require external VFB/FlyWire CAVE adapter.",
        "Pre/post synapse 3D coordinates require external FlyWire Codex/CAVE adapter.",
        "Raw EM slices require external BossDB/Neuroglancer precomputed source.",
    ],
}

DATASET_ANATOMY_SPECS: dict[str, dict[str, Any]] = {
    "fafb": _FAFB_SPECS,
    "fafb_unfiltered": _FAFB_SPECS,
    "fafb_buhmann": _FAFB_SPECS,
    "mcns": {
        "coordinate_space": "MaleCNS_native",
        "native_units": "nm",
        "render_units": "um",
        "has_skeletons": False,
        "skeleton_format": None,
        "has_neuropil_meshes": False,
        "has_synapse_coords": False,
        "has_microscopy": False,
        "license": "Janelia FlyEM Male CNS (CC BY 4.0)",
        "registration_transform": "MaleCNS native space; never substitute female FAFB skeletons",
        "missing_data_notes": [
            "3D neuron skeletons are not archived locally (requires external neuPrint MaleCNS adapter).",
            "Neuropil meshes and synapse coordinates require external neuPrint adapter.",
        ],
    },
    "mcns_neuprint": {
        "coordinate_space": "MaleCNS_native",
        "native_units": "nm",
        "render_units": "um",
        "has_skeletons": False,
        "skeleton_format": None,
        "has_neuropil_meshes": False,
        "has_synapse_coords": False,
        "has_microscopy": False,
        "license": "Janelia FlyEM Male CNS (CC BY 4.0)",
        "registration_transform": "MaleCNS native space; never substitute female FAFB skeletons",
        "missing_data_notes": [
            "3D neuron skeletons are not archived locally (requires external neuPrint adapter).",
        ],
    },
    "mcns_v09": {
        "coordinate_space": "MaleCNS_v0.9_native",
        "native_units": "nm",
        "render_units": "um",
        "has_skeletons": False,
        "skeleton_format": None,
        "has_neuropil_meshes": False,
        "has_synapse_coords": False,
        "has_microscopy": False,
        "license": "Janelia FlyEM Male CNS v0.9 (CC BY 4.0)",
        "registration_transform": "MaleCNS v0.9 native space",
        "missing_data_notes": ["3D neuron skeletons are not archived locally."],
    },
    "hemibrain": {
        "coordinate_space": "JRCFIB2018F",
        "native_units": "8nm_voxel",
        "render_units": "um",
        "has_skeletons": False,
        "skeleton_format": None,
        "has_neuropil_meshes": False,
        "has_synapse_coords": False,
        "has_microscopy": False,
        "license": "Janelia FlyEM Hemibrain v1.2.1 (CC BY 4.0)",
        "registration_transform": "JRCFIB2018F -> JRC2018F via navis-flybrains (external)",
        "missing_data_notes": [
            "3D neuron skeletons and synapse coordinates require external neuPrint hemibrain:v1.2.1 adapter.",
        ],
    },
    "banc": {
        "coordinate_space": "BANC_native",
        "native_units": "nm",
        "render_units": "um",
        "has_skeletons": False,
        "skeleton_format": None,
        "has_neuropil_meshes": False,
        "has_synapse_coords": False,
        "has_microscopy": False,
        "license": "BANC Consortium / FlyWire CAVE",
        "registration_transform": "BANC native space; never substitute FAFB skeletons",
        "missing_data_notes": [
            "3D neuron skeletons and synapse coordinates require external CAVE BANC adapter.",
        ],
    },
    "banc_v626": {
        "coordinate_space": "BANC_v626_native",
        "native_units": "nm",
        "render_units": "um",
        "has_skeletons": False,
        "skeleton_format": None,
        "has_neuropil_meshes": False,
        "has_synapse_coords": False,
        "has_microscopy": False,
        "license": "BANC Consortium / FlyWire CAVE (v626)",
        "registration_transform": "BANC v626 native space",
        "missing_data_notes": ["3D neuron skeletons are not archived locally."],
    },
}


def get_dataset_coverage(
    version: str,
    graph: ConnectomeGraph,
    references_dir: str | Path,
) -> dict[str, Any]:
    if version not in DATASET_ANATOMY_SPECS:
        raise KeyError(f"No anatomy coverage spec for {version}")
    spec = dict(DATASET_ANATOMY_SPECS[version])
    skeleton_summary = None
    if spec["has_skeletons"]:
        manifest = load_anatomy_manifest(references_dir)
        full_info = parse_ctsk_bundle(get_ctsk_path(references_dir, "full"))
        over_info = parse_ctsk_bundle(get_ctsk_path(references_dir, "overview"))
        skeleton_summary = {
            "manifest_neurons": len(manifest.get("neurons", [])),
            "full_lod": full_info,
            "overview_lod": over_info,
        }
    return {
        "version": version,
        "fly_id": graph.fly_id,
        "release": graph.release,
        "n_neurons": graph.n_neurons,
        "n_edges": graph.n_edges,
        "has_connectivity": True,
        "has_executable_model": True,
        "epistemic_tag": EpistemicStatus.ESTABLISHED_V2.value,
        "skeleton_summary": skeleton_summary,
        **spec,
    }


def get_region_hierarchy(version: str, graph: ConnectomeGraph) -> dict[str, Any]:
    spec = DATASET_ANATOMY_SPECS[version]
    types = graph.neurons["type"].astype(str)
    cx_counts = {
        "EPG": int(types.str.startswith("EPG").sum()),
        "PEN_a": int(types.str.startswith("PEN_a").sum()),
        "PEN_b": int(types.str.startswith("PEN_b").sum()),
        "PEG": int(types.str.startswith("PEG").sum()),
        "Delta7": int(types.str.startswith("Delta7").sum()),
        "ER": int(types.str.startswith("ER").sum()),
    }
    return {
        "version": version,
        "has_skeletons": spec["has_skeletons"],
        "has_neuropil_meshes": spec["has_neuropil_meshes"],
        "family_counts": cx_counts,
        "hierarchy": FBBT_REGION_TREE,
        "epistemic_tag": EpistemicStatus.ESTABLISHED_V2.value,
    }


def get_neuron_metadata(
    version: str,
    graph: ConnectomeGraph,
    references_dir: str | Path,
) -> dict[str, Any]:
    spec = DATASET_ANATOMY_SPECS[version]
    manifest_lookup: dict[str, dict[str, Any]] = {}
    overview_lookup: dict[str, dict[str, Any]] = {}
    if spec["has_skeletons"]:
        manifest = load_anatomy_manifest(references_dir)
        for entry in manifest.get("neurons", []):
            manifest_lookup[str(entry["id"])] = entry
        for entry in manifest.get("overview", {}).get("neurons", []):
            overview_lookup[str(entry["id"])] = entry

    neurons_out: list[dict[str, Any]] = []
    for idx, row in graph.neurons.iterrows():
        bid = str(row["bodyId"])
        m_entry = manifest_lookup.get(bid)
        o_entry = overview_lookup.get(bid)
        neurons_out.append({
            "index": int(idx),
            "bodyId": bid,
            "type": str(row["type"]),
            "nt_sign": float(graph.signs[idx]),
            "has_skeleton": m_entry is not None,
            "full_segments": int(m_entry["edges"]) if m_entry else 0,
            "overview_segments": int(o_entry["edges"]) if o_entry else 0,
            "length_um": None,
        })
    return {
        "version": version,
        "coordinate_space": spec["coordinate_space"],
        "render_units": spec["render_units"],
        "n_neurons": len(neurons_out),
        "neurons": neurons_out,
    }


def get_anatomy_provenance(
    version: str,
    graph: ConnectomeGraph,
    references_dir: str | Path,
) -> dict[str, Any]:
    spec = DATASET_ANATOMY_SPECS[version]
    out: dict[str, Any] = {
        "version": version,
        "fly_id": graph.fly_id,
        "release": graph.release,
        "graph_checksum": graph.checksum,
        "coordinate_space": spec["coordinate_space"],
        "native_units": spec["native_units"],
        "render_units": spec["render_units"],
        "license": spec["license"],
        "registration_transform": spec["registration_transform"],
        "epistemic_tag": EpistemicStatus.ESTABLISHED_V2.value,
    }
    if spec["has_skeletons"]:
        manifest = load_anatomy_manifest(references_dir)
        out["anatomy_source"] = manifest.get("source")
        out["anatomy_artifacts"] = manifest.get("artifacts")
    return out
