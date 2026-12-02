# Instrumentation evidence v2

This version uses two or three parallel process branches. Each branch has a vessel, two control valves, a transmitter, and a controller. The downstream valve is selected by the typed signal chain; process-only reasoning leaves both valves on the route as candidates. A geometry-based nearest-valve baseline selects the upstream decoy. Tags use random unique suffixes.

Graph, question, SVG, PNG, typed SVG reconstruction, and raster corroboration checks are recorded per example. The SVG parser reconstructs process and colored/dashed typed links from visible geometry and symbol roles, without graph IDs or edge metadata. PNG raster checks still corroborate the serialized SVG; independent PNG typed-edge recovery is not implemented. Examples are two/three branch-count topology families, not a broad topology benchmark. Model and independent human evaluation remain pending.

Rebuild with `uv run python scripts/build_instrumentation_evidence_v2.py`. The script refuses to overwrite existing evidence.
