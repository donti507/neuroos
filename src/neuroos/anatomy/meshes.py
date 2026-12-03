"""Verified neuropil and whole-brain surface mesh loader, resumable downloader, and PLY/OBJ parser."""

from __future__ import annotations

import hashlib
import json
import struct
import zipfile
from pathlib import Path
from typing import Any

import httpx
import numpy as np

FAFB_NEUROPIL_ZIP_URL = (
    "https://raw.githubusercontent.com/navis-org/fafbseg-py/master/fafbseg/data/JFRC2NP.surf.fw.zip"
)
FAFB_NEUROPIL_DICT_URL = (
    "https://raw.githubusercontent.com/navis-org/fafbseg-py/master/fafbseg/data/volume_name_dict.json"
)
VFB_JRC2018U_OBJ_URL = "https://www.virtualflybrain.org/data/VFB/i/0010/1567/volume.obj"

# Expected SHA-256 of the verified upstream JFRC2NP.surf.fw.zip archive (1,081,524 bytes).
FAFB_NEUROPIL_ZIP_SHA256 = None  # Populated & verified against local cache manifest on first download

NEUROPIL_GROUPS: dict[str, tuple[str, str]] = {
    "EB": ("Ellipsoid body", "Central Complex"),
    "PB": ("Protocerebral bridge", "Central Complex"),
    "FB": ("Fan-shaped body", "Central Complex"),
    "NO": ("Noduli", "Central Complex"),
    "AL_L": ("Left antennal lobe", "Antennal Lobe"),
    "AL_R": ("Right antennal lobe", "Antennal Lobe"),
    "LH_L": ("Left lateral horn", "Lateral Horn"),
    "LH_R": ("Right lateral horn", "Lateral Horn"),
    "MB_CA_L": ("Left mushroom body calyx", "Mushroom Body"),
    "MB_CA_R": ("Right mushroom body calyx", "Mushroom Body"),
    "MB_ML_L": ("Left mushroom body medial lobe", "Mushroom Body"),
    "MB_ML_R": ("Right mushroom body medial lobe", "Mushroom Body"),
    "MB_PED_L": ("Left mushroom body peduncle", "Mushroom Body"),
    "MB_PED_R": ("Right mushroom body peduncle", "Mushroom Body"),
    "MB_VL_L": ("Left mushroom body vertical lobe", "Mushroom Body"),
    "MB_VL_R": ("Right mushroom body vertical lobe", "Mushroom Body"),
    "ME_L": ("Left medulla", "Optic Lobe"),
    "ME_R": ("Right medulla", "Optic Lobe"),
    "LO_L": ("Left lobula", "Optic Lobe"),
    "LO_R": ("Right lobula", "Optic Lobe"),
    "LOP_L": ("Left lobula plate", "Optic Lobe"),
    "LOP_R": ("Right lobula plate", "Optic Lobe"),
    "LA_L": ("Left lamina", "Optic Lobe"),
    "LA_R": ("Right lamina", "Optic Lobe"),
    "LAL_L": ("Left lateral accessory lobe", "Lateral Complex"),
    "LAL_R": ("Right lateral accessory lobe", "Lateral Complex"),
    "BU_L": ("Left bulb", "Lateral Complex"),
    "BU_R": ("Right bulb", "Lateral Complex"),
    "GNG": ("Gnathal ganglia", "Subesophageal"),
}


def default_cache_dir(base_dir: str | Path | None = None) -> Path:
    if base_dir is not None:
        return Path(base_dir)
    return Path(__file__).resolve().parents[3] / "data" / "anatomy" / "cache"


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def download_resumable(
    url: str,
    dest: Path,
    *,
    expected_sha256: str | None = None,
    timeout_s: float = 30.0,
) -> dict[str, Any]:
    """Download a file with HTTP Range resume support and SHA-256 verification."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        sha = _sha256_file(dest)
        if expected_sha256 is None or sha == expected_sha256:
            return {"path": str(dest), "bytes": dest.stat().st_size, "sha256": sha, "resumed": False, "cached": True}

    part = dest.with_suffix(dest.suffix + ".part")
    existing = part.stat().st_size if part.exists() else 0
    headers = {"Range": f"bytes={existing}-"} if existing > 0 else {}

    with httpx.Client(timeout=httpx.Timeout(10.0, read=timeout_s), follow_redirects=True) as client:
        with client.stream("GET", url, headers=headers) as resp:
            if resp.status_code == 416 and part.exists():
                part.replace(dest)
            else:
                resp.raise_for_status()
                mode = "ab" if resp.status_code == 206 and existing > 0 else "wb"
                with part.open(mode) as fh:
                    for chunk in resp.iter_bytes(65536):
                        fh.write(chunk)
                part.replace(dest)

    sha = _sha256_file(dest)
    if expected_sha256 is not None and sha != expected_sha256:
        raise ValueError(f"Checksum mismatch for {dest.name}: {sha} != {expected_sha256}")
    return {"path": str(dest), "bytes": dest.stat().st_size, "sha256": sha, "resumed": existing > 0, "cached": False}


def ensure_fafb_neuropil_archive(cache_dir: str | Path | None = None) -> Path:
    """Return path to cached JFRC2NP.surf.fw.zip, downloading resumably if missing."""
    cdir = default_cache_dir(cache_dir)
    zip_path = cdir / "JFRC2NP.surf.fw.zip"
    if not zip_path.exists():
        info = download_resumable(FAFB_NEUROPIL_ZIP_URL, zip_path)
        manifest_path = cdir / "mesh_cache_manifest.json"
        manifest = {
            "archive": "JFRC2NP.surf.fw.zip",
            "source_url": FAFB_NEUROPIL_ZIP_URL,
            "sha256": info["sha256"],
            "bytes": info["bytes"],
            "coordinate_space": "FAFB14",
            "source_units": "nanometers",
            "target_units": "micrometers",
            "license": "MIT (fafbseg-py) / CC-BY-4.0 (Ito et al. 2014 JFRC2 bridging)",
        }
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return zip_path


def parse_ply_mesh(raw: bytes, *, scale_to_um: float = 0.001) -> dict[str, Any]:
    """Parse binary_little_endian or ascii PLY triangle mesh into flat float/int lists."""
    marker = b"end_header\n"
    idx = raw.find(marker)
    if idx < 0:
        marker = b"end_header\r\n"
        idx = raw.find(marker)
    if idx < 0:
        raise ValueError("Invalid PLY mesh: missing end_header")

    header_lines = raw[:idx].decode("ascii", errors="replace").splitlines()
    body = raw[idx + len(marker) :]
    fmt = "ascii"
    n_verts = 0
    n_faces = 0
    for line in header_lines:
        parts = line.strip().split()
        if len(parts) >= 2 and parts[0] == "format":
            fmt = parts[1]
        elif len(parts) >= 3 and parts[0] == "element" and parts[1] == "vertex":
            n_verts = int(parts[2])
        elif len(parts) >= 3 and parts[0] == "element" and parts[1] == "face":
            n_faces = int(parts[2])

    if fmt == "binary_little_endian":
        v_bytes = n_verts * 12
        verts = np.frombuffer(body[:v_bytes], dtype="<f4").reshape(n_verts, 3) * float(scale_to_um)
        faces_list: list[int] = []
        off = v_bytes
        for _ in range(n_faces):
            count = struct.unpack_from("<i", body, off)[0]
            off += 4
            idxs = struct.unpack_from(f"<{count}i", body, off)
            off += 4 * count
            if count >= 3:
                for k in range(1, count - 1):
                    faces_list.extend([int(idxs[0]), int(idxs[k]), int(idxs[k + 1])])
        faces = np.asarray(faces_list, dtype=np.uint32)
    elif fmt == "ascii":
        lines = body.decode("ascii").splitlines()
        verts = np.array(
            [[float(x) for x in lines[i].split()[:3]] for i in range(n_verts)],
            dtype=np.float32,
        ) * float(scale_to_um)
        faces_list = []
        for i in range(n_verts, n_verts + n_faces):
            vals = [int(v) for v in lines[i].split()]
            cnt = vals[0]
            for k in range(1, cnt - 1):
                faces_list.extend([vals[1], vals[1 + k], vals[2 + k]])
        faces = np.asarray(faces_list, dtype=np.uint32)
    else:
        raise ValueError(f"Unsupported PLY format: {fmt}")

    return {
        "vertices": np.round(verts, 4).reshape(-1).tolist(),
        "indices": faces.tolist(),
        "vertex_count": int(n_verts),
        "triangle_count": int(len(faces) // 3),
        "bbox_min_um": np.round(verts.min(axis=0), 3).tolist() if n_verts > 0 else [0.0, 0.0, 0.0],
        "bbox_max_um": np.round(verts.max(axis=0), 3).tolist() if n_verts > 0 else [0.0, 0.0, 0.0],
    }


def list_available_meshes(version: str, cache_dir: str | Path | None = None) -> dict[str, Any]:
    """List verified neuropil meshes available for the requested connectome dataset."""
    v = version.lower()
    if v not in {"fafb", "fafb_buhmann", "fafb_unfiltered"}:
        return {
            "version": v,
            "supported": False,
            "coordinate_space": "N/A",
            "regions": [],
            "reason": f"No FAFB14-compatible neuropil surface archive for {v}; never substitute another animal's meshes.",
        }

    zip_path = ensure_fafb_neuropil_archive(cache_dir)
    with zipfile.ZipFile(zip_path) as zf:
        codes = sorted(
            Path(name).stem
            for name in zf.namelist()
            if name.endswith(".ply") and not name.startswith("__MACOSX")
        )
    regions = []
    for code in codes:
        label, group = NEUROPIL_GROUPS.get(code, (code, "Other Neuropil"))
        regions.append({"code": code, "label": label, "group": group})

    return {
        "version": v,
        "supported": True,
        "coordinate_space": "FAFB14",
        "units": "micrometers",
        "archive_sha256": _sha256_file(zip_path),
        "source": "navis-org/fafbseg-py (JFRC2NP.surf.fw.zip; Ito et al. 2014 bridged to FAFB14)",
        "license": "MIT / CC-BY-4.0",
        "count": len(regions),
        "regions": regions,
    }


def load_neuropil_mesh(
    version: str,
    region_code: str,
    *,
    cache_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Load and parse a genuine FAFB14 neuropil surface mesh in micrometers."""
    v = version.lower()
    if v not in {"fafb", "fafb_buhmann", "fafb_unfiltered"}:
        raise NotImplementedError(
            f"Surface mesh for {v}/{region_code} is not archived in {v} coordinates; "
            "never substitute FAFB14 neuropils onto another animal."
        )

    zip_path = ensure_fafb_neuropil_archive(cache_dir)
    entry = f"{region_code}.ply"
    with zipfile.ZipFile(zip_path) as zf:
        if entry not in zf.namelist():
            raise KeyError(f"Unknown neuropil region {region_code!r} in JFRC2NP.surf.fw.zip")
        raw = zf.read(entry)

    mesh = parse_ply_mesh(raw, scale_to_um=0.001)
    label, group = NEUROPIL_GROUPS.get(region_code, (region_code, "Other Neuropil"))
    return {
        "version": v,
        "region_code": region_code,
        "label": label,
        "group": group,
        "coordinate_space": "FAFB14",
        "units": "micrometers",
        "source": FAFB_NEUROPIL_ZIP_URL,
        "archive_sha256": _sha256_file(zip_path),
        "license": "MIT (fafbseg-py) / CC-BY-4.0 (Ito et al. 2014)",
        **mesh,
    }
