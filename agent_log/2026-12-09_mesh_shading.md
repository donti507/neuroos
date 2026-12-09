# Mesh shading and homepage viewer

Acceptance criteria: smooth double-sided neuronal meshes, dark initial appearance with persistent Light selection, and a live mesh homepage with skeleton fallback. Capture both Explore presets and Home after loading the real GLB.

Updated the shared neuron materials, recomputed normals, adjusted scene lighting, and guarded against invalid fragment lighting on thin geometry. Home now uses the same lazy-loaded mesh and skeleton renderer as Explore. Chromium verified mesh mode on both pages, switching Home to lines, both Explore camera presets, and persistence of an explicit Light choice. In the inspected Home anatomy crop, the revised shader eliminated pixels with all three RGB channels below 25. All eight site tests passed.
