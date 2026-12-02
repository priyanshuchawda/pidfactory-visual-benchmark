# Discriminative synthesis v1

This evidence package demonstrates graph-derived task selection against executable alternative solvers. It is **method validation with synthetic solver outputs**, not model inference, human review, or evidence about internal model reasoning.

## Reproduce

From the repository root:

```bash
uv run python scripts/build_discriminative_demo.py
```

The script composes seven monotone series/parallel dependency expressions at four seeds each, evaluates direction-intervention states with PIDFactory's question oracle, and adds constrained-route questions on the same graphs. It also adds a separately generated route-count task where a declared unconnected crossing is treated as a junction by one executable alternative solver. The pool contains 577 task candidates. Each candidate is scored against the typed reference oracle and registered behavior strategies. Selection is a deterministic greedy set-cover heuristic with at most one task per intervention graph ID and a requested maximum budget of 12.

Every selected graph is rendered to PNG and SVG, then checked by the existing graph, oracle, geometry, image, raster, and visual-quality validators. A separate visible-geometry parser reconstructs labels, supported equipment glyphs, filled junctions, solid pipe endpoints, and arrow direction from the serialized SVG while ignoring all IDs and `data-*` metadata. It recomputes the supported route question from that recovered graph and requires agreement before accepting the item. A raster corroboration pass then samples PNG pixels at the SVG-derived process-line and arrow locations, rejecting erased or missing ink. This verifies SVG-to-PNG preservation for these features; it is not a graph reconstruction from PNG alone, OCR, or a general visual parser. A selected item that fails any gate aborts the build. See `report.json` and `index.html`; the JSON stores oracle and strategy predictions for internal inspection.

## Pilot result

The candidate pool contains 42 distinguishable pairs among ten declared solvers. The greedy selector covers all 42 pairs with seven tasks. At the same 12-task maximum and one-task-per-intervention-graph cap, 1,000 uniform random draws have mean pair coverage 0.728 (population SD 0.081, range 0.500–0.976); none matched the selected suite in this run.

This is a finite algorithm check on the generated candidate pool, not an inferential comparison. Candidate tasks share a small set of series/parallel generators and intervention families, so they are not 576 independent graph structures. The random result also shows that a good random draw can match targeted selection. The result supports continuing to test discriminative selection; it does not establish general superiority.

## Implemented solver scope

The executable registry includes the reference oracle, direction blindness, reversed direction, ignored required entities, ignored excluded entities, ignored route constraints, first enumerated route, crossing-as-junction, always-true and always-false strategies. `first_enumerated_route` is a deterministic graph-order baseline; it does not model visual upper/lower branch selection. The crossing strategy uses declared crossing locations from generated layout geometry and applies a fixed junction-confusion rule; it is not a model prediction or a perceptual parser.

This slice does not yet implement visual-proximity, signal-as-process, hidden-evidence, or geometry-based strategy solvers. PNG-to-graph reconstruction, complete answerability proofs for these tasks, and real-model evaluation remain separate work.

The current relationship reconstruction is an SVG parse-back for the controlled symbol grammar, not general P&ID OCR and not PNG-to-graph recovery. The graph is used only to map opaque question argument IDs to visible tags and to compare the recovered relationships; node positions, labels, connectivity, and direction come from SVG shape geometry and text. PNG raster corroboration checks line and arrow ink at the SVG-derived locations. The parser rejects unsupported or incomplete symbols instead of silently treating them as verified. Mutation tests remove an arrow, remove a tag, reverse a visible arrow, and erase a process line from the PNG.
