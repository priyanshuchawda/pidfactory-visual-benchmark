# Response-collapse diagnostic v1

A balanced 48-task exploratory set: eight independently generated graphs at each of six levels, four true and four false per level. Each task has image, directed edge-list, adjacency-list and typed-graph JSON evidence requests, crossed with Boolean JSON, plain YES/NO and randomized multiple-choice response contracts (576 requests total).

`requests.jsonl`, PNG/SVG files, `tasks.jsonl` and the manifest are answer-free. The owner key with answers, graph certificates and oracle arguments is written separately to the local `runs/` path. Never upload or commit that key. The package is frozen before model evaluation; any revisions must use a new version directory.

Every task passed semantic graph validation, registered-oracle recomputation, final SVG geometry checks, PNG artifact checks and answer balance. The renderer's current visual checks are not a general independent raster graph parser. Independent human review is pending.

Rebuild a new frozen version with `uv run python scripts/build_response_collapse_diagnostic.py --out docs/evidence/response_collapse_diagnostic_v2 --owner-key-out runs/response_collapse_diagnostic_v2_owner_key.private.json`.

After publishing the package to `main`, qualify the Colab runner with `colab run --gpu T4 --timeout 0 --env PIDFACTORY_LIMIT=12 scripts/run_response_collapse_colab.py`. The runner downloads only this answer-free package and does not read the private owner key.
