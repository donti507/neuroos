# Ultra surface QA — PR #44

The published ultra assets must not be treated as validated just because they decode. Independent decoding of the actual compressed position and triangle buffers showed:

| Male CNS body ID | Ultra/overview box IoU | Legacy HD/overview box IoU |
| --- | ---: | ---: |
| 14507 | 0.189572 | 0.989521 |
| 10539 | 0.186069 | 0.990743 |
| 11307 | 0.257978 | 0.998465 |

For 14507, the 33,375-triangle ultra asset contains edges as long as 152.92 µm (overview maximum 5.75 µm). Its largest connected components extend well outside the original bounds; this is not an unused-vertex issue. The independently packaged 7,997-triangle HD EPG mesh has maximum edge length 4.03 µm. No arbitrary coordinate transform, vertex trimming or interpolation can establish biological correctness.

The viewer now rejects geometry at IoU <= 0.90 or with excessive triangle-edge length (>3x the reference maximum, a display QA heuristic), falls back to the existing SHA-256-checked HD family asset for the exact ID, and independently checks that replacement. The badge explicitly identifies HD as a fallback, never as ultra. If both candidates fail, the overview remains. The optional smoothed overview is also checked before activation. The original GLBs are unchanged.

True ultra detail remains blocked until the faulty assets can be regenerated from the original male-cns:v1.0 reconstruction, with source checksums, explicit unit conversion, controlled simplification/smoothing and geometry checks. Official data: https://male-cns.janelia.org/download/. Bounding-box and edge checks are screening tests, not complete anatomical validation. Browser screenshots and CI are required before merging.

The new Node regression decodes the real 14507 GLBs and separately checks rejection and HD acceptance. The browser test requires aligned higher-detail geometry, verifies the explicit tier, and still enforces the original 90% threshold.
