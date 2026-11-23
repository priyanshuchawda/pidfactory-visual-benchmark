# Library notices and standards scope

## Locked runtime dependencies

Versions below were installed from `uv.lock` on 2026-11-23 with Python 3.13.17. The lockfile is authoritative; this table is a human-readable notice.

| Package | Version | License metadata observed locally | Use |
|---|---:|---|---|
| cairosvg | 2.9.1 | LGPL-3.0-or-later | SVG → PNG rasterization |
| networkx | 3.7 | See upstream distribution metadata | Graph projections and reachability cross-checks |
| pillow | 13.0.0 | See upstream distribution metadata | PNG decode, size and nonblank QA |
| pydantic | 2.14.4 | See upstream distribution metadata | Typed boundary schemas and config validation |
| pyyaml | 6.0.4 | MIT | Safe config parsing |
| rich | 14.3.4 | MIT | CLI diagnostics |
| svgwrite | 1.4.3 | MIT | Deterministic SVG generation |
| typer | 0.29.2 | See upstream distribution metadata | CLI |

Development tools in the lockfile: hypothesis 6.170.17, mypy 1.20.2, pytest 9.2.0, pytest-cov 7.1.0, ruff 0.17.6, and their transitive dependencies.

## pyDEXPI

The owner explicitly permitted pyDEXPI use: “i mean its ok dont think of license and all you can use pyDEXPI if needed its allowed” (`docs/DECISIONS.md`, ADR-001). It is **not** a runtime dependency in this build. The project-owned typed graph already provides deterministic ports, junctions, process/signal separation and executable oracles; adding pyDEXPI would not improve those P0/P1 gates. If future DEXPI interchange requires it, record the exact version and obligations here and in `uv.lock` before adoption.

## Standards scope

The symbols, line styles and legend in `src/pidfactory/domain/symbol_legend.py` are original, simplified conventions for this benchmark. They are not copied ISO/ISA/DEXPI figures and do not establish compliance with any published standard. Any statement about real-plant safety, engineering adequacy or certification is explicitly out of scope.

The local `pyDEXPI_docs/` checkout is reference material only, ignored by Git, and is not imported, copied into outputs, or distributed.
