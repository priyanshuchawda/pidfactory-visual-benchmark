"""Shared render + validation pipeline used by generation and pair builders."""

from __future__ import annotations

from dataclasses import dataclass

from pidfactory.canonical import sha256_hex
from pidfactory.domain.schema import DiagramGraph
from pidfactory.layout.geometry import GeometryIR
from pidfactory.layout.routing import build_geometry, reconcile_crossing_declarations
from pidfactory.oracle import QuestionSpec
from pidfactory.render import RenderProfile, render_png, render_svg
from pidfactory.validate import (
    ValidationReport,
    validate_geometry,
    validate_graph,
    validate_image,
    validate_oracle,
)


@dataclass(frozen=True)
class RenderArtifacts:
    """All rendered artifacts for one graph/layout combination."""

    graph: DiagramGraph
    geometry: GeometryIR
    svg_text: str
    svg_hash: str
    png_bytes: bytes
    png_hash: str
    render_profile: RenderProfile = "benchmark_clean"
    debug_overlays: bool = False


def prepare_graph_geometry(
    graph: DiagramGraph,
    *,
    svg_width: int,
    svg_height: int,
    font_size: int,
) -> tuple[DiagramGraph, str]:
    """Reconcile crossing markers with the layout before question generation.

    The returned graph is safe to pass to both :func:`generate_question` and
    :func:`render_graph`; its semantic hash is unchanged because crossing ids
    live in layout metadata only.
    """
    raw = graph.metadata.get("crossing_ids", [])
    intended = graph.metadata.get("intended_crossing_count")
    if not isinstance(intended, int) or intended < 0:
        declared = (
            len([item for item in raw if isinstance(item, str)]) if isinstance(raw, list) else 0
        )
        graph = graph.model_copy(
            update={"metadata": {**graph.metadata, "intended_crossing_count": declared}}
        )
    probe = build_geometry(
        graph,
        svg_width=svg_width,
        svg_height=svg_height,
        font_size=font_size,
        layout_key=graph.layout_key,
    )
    return reconcile_crossing_declarations(graph, probe)


def render_graph(
    graph: DiagramGraph,
    *,
    svg_width: int,
    svg_height: int,
    font_size: int,
    png_width: int,
    png_height: int,
    profile: RenderProfile = "benchmark_clean",
    debug_overlays: bool = False,
) -> RenderArtifacts:
    """Build geometry, SVG and PNG for one graph."""
    geometry = build_geometry(
        graph,
        svg_width=svg_width,
        svg_height=svg_height,
        font_size=font_size,
        layout_key=graph.layout_key,
    )
    svg_text = render_svg(
        graph,
        geometry,
        svg_width=svg_width,
        svg_height=svg_height,
        font_size=font_size,
        profile=profile,
        debug_overlays=debug_overlays,
    )
    png_bytes = render_png(svg_text, width=png_width, height=png_height)
    return RenderArtifacts(
        graph=graph,
        geometry=geometry,
        svg_text=svg_text,
        svg_hash=sha256_hex(svg_text.encode("utf-8")),
        png_bytes=png_bytes,
        png_hash=sha256_hex(png_bytes),
        render_profile=profile,
        debug_overlays=debug_overlays,
    )


def validate_artifacts(
    artifacts: RenderArtifacts,
    spec: QuestionSpec,
    *,
    png_width: int,
    png_height: int,
) -> dict[str, ValidationReport]:
    """Run graph, oracle, geometry and image validation on rendered artifacts."""
    return {
        "graph": validate_graph(artifacts.graph, spec=spec),
        "oracle": validate_oracle(artifacts.graph, spec),
        "geometry": validate_geometry(artifacts.graph, artifacts.geometry, artifacts.svg_text),
        "image": validate_image(
            artifacts.png_bytes,
            width=png_width,
            height=png_height,
            geometry=artifacts.geometry,
        ),
    }
