## Default anatomical rendering

Acceptance criteria: default to antialiased 1.25 CSS-pixel type-coloured skeletons and solid mesh-derived soma regions, preserve ER focus and theme controls, make full surfaces optional, support on-demand per-family HD manifests, and capture both running viewers.

Implemented the batched screen-space skeletons in `site/js/scene3d.mjs`, mesh-derived regional geometry and subtype colours, and family HD requests on selection and zoom. Surface mode reuses the per-neuron materials. The extraction tool, region table, license notes and cube/coverage regression tests accompany the renderer.

Verification: `node --test site/tests/*.test.mjs` passed. Chromium WebGL checks covered default skeletons, Surface mode, ER visibility, ellipsoid-body orientation, Home, and a test manifest that loaded a family GLB on selection and replaced its matching coarse surfaces once. The distributed manifest currently has no HD entries. Side-by-side screenshots use the ConnectomeTwin FlyWire overview at commit `2e6ddbf` and the NeuroOS Male CNS default. No laptop frame-rate measurement was performed.
