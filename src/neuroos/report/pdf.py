"""Pure-Python citable PDF 1.4 report writer with exact report.json numbers."""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any

DOI = "10.5281/zenodo.24989279"


def neuroos_version() -> str:
    try:
        return version("neuroos")
    except PackageNotFoundError:
        from neuroos import __version__

        return __version__


def sha256_file(path: str | Path) -> str:
    p = Path(path)
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _ascii_safe(text: str) -> str:
    replaced = text.replace("\u2192", "->").replace("\u2014", "--").replace("\u2013", "-")
    return replaced.encode("ascii", errors="replace").decode("ascii")


def _pdf_escape(text: str) -> str:
    safe = _ascii_safe(text)
    return safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _wrap_line(text: str, width: int = 88) -> list[str]:
    if len(text) <= width:
        return [text]
    words = text.split(" ")
    out: list[str] = []
    cur = ""
    for w in words:
        if not cur:
            cur = w
        elif len(cur) + 1 + len(w) <= width:
            cur = f"{cur} {w}"
        else:
            out.append(cur)
            cur = w
    if cur:
        out.append(cur)
    return out or [""]


def build_pdf_bytes(lines: list[tuple[str, int, str]]) -> bytes:
    """Build a multi-page PDF 1.4 document from (font_key, font_size, text) lines.

    font_key: 'F1' (Helvetica), 'F2' (Helvetica-Bold), 'F3' (Courier)
    """
    page_w, page_h = 612, 792
    margin_x = 48
    start_y = 744
    bottom_y = 54

    pages_ops: list[list[str]] = [[]]
    y = start_y
    for font_key, font_size, raw_text in lines:
        leading = max(14, int(font_size * 1.35))
        wrapped = _wrap_line(raw_text, width=90 if font_key != "F3" else 84)
        for seg in wrapped:
            if y < bottom_y:
                pages_ops.append([])
                y = start_y
            escaped = _pdf_escape(seg)
            pages_ops[-1].append(f"BT /{font_key} {font_size} Tf {margin_x} {y} Td ({escaped}) Tj ET")
            y -= leading

    # Object numbering:
    # 1: Catalog, 2: Pages, 3: F1 Helvetica, 4: F2 Helvetica-Bold, 5: F3 Courier
    # Then for each page i: (6 + 2*i) = Page, (7 + 2*i) = Content stream
    objects: list[bytes] = []
    page_obj_ids = [6 + 2 * i for i in range(len(pages_ops))]
    kids_str = " ".join(f"{pid} 0 R" for pid in page_obj_ids)

    objects.append(b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")
    objects.append(f"2 0 obj\n<< /Type /Pages /Kids [{kids_str}] /Count {len(pages_ops)} >>\nendobj\n".encode("ascii"))
    objects.append(b"3 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n")
    objects.append(b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>\nendobj\n")
    objects.append(b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Courier >>\nendobj\n")

    for i, ops in enumerate(pages_ops):
        page_id = 6 + 2 * i
        stream_id = 7 + 2 * i
        stream_bytes = ("\n".join(ops) + "\n").encode("ascii")
        page_obj = (
            f"{page_id} 0 obj\n"
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {page_w} {page_h}] "
            f"/Resources << /Font << /F1 3 0 R /F2 4 0 R /F3 5 0 R >> >> "
            f"/Contents {stream_id} 0 R >>\n"
            "endobj\n"
        ).encode("ascii")
        stream_obj = (
            f"{stream_id} 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
            + stream_bytes
            + b"endstream\nendobj\n"
        )
        objects.append(page_obj)
        objects.append(stream_obj)

    chunks = [b"%PDF-1.4\n"]
    offsets = [0]
    pos = len(chunks[0])
    for obj in objects:
        offsets.append(pos)
        chunks.append(obj)
        pos += len(obj)

    xref_pos = pos
    xref_lines = [f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("ascii")]
    for off in offsets[1:]:
        xref_lines.append(f"{off:010d} 00000 n \n".encode("ascii"))
    trailer = (
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\n"
        f"startxref\n{xref_pos}\n%%EOF\n"
    ).encode("ascii")
    return b"".join(chunks + xref_lines + [trailer])


def _fmt_exact(val: Any) -> str:
    if val is None:
        return "null"
    if isinstance(val, (int, float)):
        return repr(val)
    return str(val)


def render_report_pdf(
    report: dict[str, Any],
    *,
    input_sha256s: dict[str, str] | None = None,
    generated_utc: str | None = None,
) -> bytes:
    """Render a citable PDF matching report.json numbers and provenance."""
    date_str = generated_utc or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    ver = neuroos_version()
    secs = report["sections"]
    s1 = secs["wiring_difference"]
    s2 = secs["drift_prediction"]
    s3 = secs["bump_loss_early_warning"]
    s4 = secs["failure_type_simulation"]
    counts = s4["counts"]

    lines: list[tuple[str, int, str]] = [
        ("F2", 15, "NeuroOS Robustness Report"),
        ("F1", 10, f"Source: {report['source_network']} -> Target: {report['target_version']} | scale: {_fmt_exact(report['scale'])}"),
        ("F1", 10, f"Model class: {report['model_class']}"),
        ("F1", 10, f"NeuroOS version: {ver} | Git commit: {report['commit_hash']}"),
        ("F1", 10, f"DOI: {DOI} | Date (UTC): {date_str}"),
        ("F1", 10, f"Disclaimer: {report['disclaimer']}"),
        ("F1", 10, ""),
        ("F2", 11, "Input SHA-256 Checksums"),
    ]
    for label, digest in sorted((input_sha256s or {}).items()):
        lines.append(("F3", 9, f"{label}: {digest}"))

    lines.extend(
        [
            ("F1", 10, ""),
            ("F2", 12, f"1. Wiring Difference [{s1['label']}]"),
            ("F3", 9, f"raw_thinned_mean = {_fmt_exact(s1['raw_thinned_mean'])}"),
            ("F3", 9, f"noise_floor_mean = {_fmt_exact(s1['noise_floor_mean'])}"),
            ("F3", 9, f"excess_mean = {_fmt_exact(s1['excess_mean'])}"),
            ("F3", 9, f"depth = {_fmt_exact(s1['depth'])} | threshold = {_fmt_exact(s1['threshold'])} | reps = {_fmt_exact(s1['reps'])}"),
            ("F1", 10, ""),
            ("F2", 12, f"2. Drift Prediction [{s2['label']}]"),
            ("F3", 9, f"median_abs_change_rad = {_fmt_exact(s2['median_abs_change_rad'])}"),
            ("F3", 9, f"max_abs_change_rad = {_fmt_exact(s2['max_abs_change_rad'])}"),
            ("F3", 9, f"valid_fraction = {_fmt_exact(s2['valid_fraction'])}"),
            ("F1", 10, ""),
            ("F2", 12, f"3. Bump-Loss Early Warning [{s3['label']}]"),
            ("F3", 9, f"median_prob_any_loss = {_fmt_exact(s3['median_prob_any_loss'])}"),
            ("F3", 9, f"fraction_gt_0_5 = {_fmt_exact(s3['fraction_gt_0_5'])}"),
            ("F1", 10, ""),
            ("F2", 12, f"4. Failure Type Simulation [{s4['label']}]"),
            ("F3", 9, f"horizon = {_fmt_exact(s4['horizon'])} | n_starts = {_fmt_exact(s4['n_starts'])}"),
            ("F3", 9, f"intact = {_fmt_exact(counts['intact'])}"),
            ("F3", 9, f"drift = {_fmt_exact(counts['drift'])}"),
            ("F3", 9, f"collapse = {_fmt_exact(counts['collapse'])}"),
            ("F3", 9, f"runaway = {_fmt_exact(counts['runaway'])}"),
            ("F3", 9, f"baseline_lost_count = {_fmt_exact(s4['baseline_lost_count'])}"),
        ]
    )
    return build_pdf_bytes(lines)


def render_compare_pdf(
    report: dict[str, Any],
    *,
    commit_hash: str = "unknown",
    input_sha256s: dict[str, str] | None = None,
    generated_utc: str | None = None,
) -> bytes:
    """Render a citable PDF for neuroos compare reports."""
    date_str = generated_utc or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    ver = neuroos_version()
    wd = report["wiring_difference"]

    lines: list[tuple[str, int, str]] = [
        ("F2", 15, f"NeuroOS Circuit Comparison: {report['circuit_a']} vs {report['circuit_b']}"),
        ("F1", 10, f"Status: {report['status']} -- {report['status_reason']}"),
        ("F1", 10, f"NeuroOS version: {ver} | Git commit: {commit_hash}"),
        ("F1", 10, f"DOI: {DOI} | Date (UTC): {date_str}"),
        ("F1", 10, f"Disclaimer: {report['disclaimer']}"),
        ("F1", 10, ""),
        ("F2", 11, "Input SHA-256 Checksums"),
    ]
    for label, digest in sorted((input_sha256s or {}).items()):
        lines.append(("F3", 9, f"{label}: {digest}"))

    lines.extend(
        [
            ("F1", 10, ""),
            ("F2", 12, f"Wiring Difference [{wd['status']}]"),
            ("F3", 9, f"matching_method = {wd['matching_method']}"),
            ("F3", 9, f"matched_count = {_fmt_exact(wd['matched_count'])}"),
            ("F3", 9, f"unmatched_a_count = {_fmt_exact(wd['unmatched_a_count'])}"),
            ("F3", 9, f"unmatched_b_count = {_fmt_exact(wd['unmatched_b_count'])}"),
            ("F3", 9, f"weight_correlation = {_fmt_exact(wd['weight_correlation'])}"),
            ("F3", 9, f"edge_jaccard = {_fmt_exact(wd['edge_jaccard'])}"),
            ("F3", 9, f"normalized_frobenius_diff = {_fmt_exact(wd['normalized_frobenius_diff'])}"),
        ]
    )
    return build_pdf_bytes(lines)
