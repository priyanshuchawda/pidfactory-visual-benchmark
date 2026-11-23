"""Computed graph and drawing difficulty metrics.

Difficulty is measured from the final semantic graph and geometry, not asserted
by question templates. These metrics are diagnostics: they guide balanced
sampling and reporting, and they never change an oracle answer.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import pairwise

from pidfactory.domain.graph import enumerate_process_paths
from pidfactory.domain.schema import ComponentType, DiagramGraph, EdgeKind
from pidfactory.layout.geometry import GeometryIR


@dataclass(frozen=True)
class ComplexityMetrics:
    """Structural and visual complexity features for one graph/layout."""

    component_count: int
    junction_count: int
    connection_count: int
    process_edge_count: int
    signal_edge_count: int
    instrument_count: int
    max_process_out_degree: int
    path_multiplicity: int
    crossing_count: int
    label_density: int
    route_length: float
    score: int
    band: str

    def as_dict(self) -> dict[str, object]:
        return {
            "component_count": self.component_count,
            "junction_count": self.junction_count,
            "connection_count": self.connection_count,
            "process_edge_count": self.process_edge_count,
            "signal_edge_count": self.signal_edge_count,
            "instrument_count": self.instrument_count,
            "max_process_out_degree": self.max_process_out_degree,
            "path_multiplicity": self.path_multiplicity,
            "crossing_count": self.crossing_count,
            "label_density": self.label_density,
            "route_length": round(self.route_length, 2),
            "score": self.score,
            "band": self.band,
        }


def _band(score: int) -> str:
    if score <= 8:
        return "easy"
    if score <= 16:
        return "moderate"
    return "hard"


def compute_complexity(
    graph: DiagramGraph, geometry: GeometryIR | None = None
) -> ComplexityMetrics:
    """Compute structural complexity and an optional layout-based route length."""
    process_edges = [
        connection for connection in graph.connections if connection.kind is EdgeKind.PROCESS_PIPE
    ]
    signal_edges = [
        connection
        for connection in graph.connections
        if connection.kind in {EdgeKind.CONTROL_SIGNAL, EdgeKind.MEASUREMENT_LINK}
    ]
    instruments = [
        component
        for component in graph.components
        if component.type
        in {
            ComponentType.PRESSURE_TRANSMITTER,
            ComponentType.CONTROLLER,
            ComponentType.CONTROL_VALVE,
        }
    ]
    out_degree: dict[str, int] = {}
    for connection in process_edges:
        owner = graph.endpoint_owner_id(connection.source)
        out_degree[owner] = out_degree.get(owner, 0) + 1
    inlets = [item for item in graph.components if item.type is ComponentType.INLET]
    outlets = [item for item in graph.components if item.type is ComponentType.OUTLET]
    paths: list[tuple[list[str], list[str]]] = []
    if inlets and outlets:
        for source in inlets:
            for target in outlets:
                paths.extend(enumerate_process_paths(graph, source.id, target.id, max_paths=32))
    raw_crossings = graph.metadata.get("crossing_ids", [])
    crossing_count = len(raw_crossings) if isinstance(raw_crossings, list) else 0
    if geometry is not None:
        crossing_count = max(crossing_count, len(geometry.crossings))
        route_length = sum(
            abs(point_b.x - point_a.x) + abs(point_b.y - point_a.y)
            for points in geometry.routes.values()
            for point_a, point_b in pairwise(points)
        )
    else:
        route_length = 0.0
    label_density = len(graph.components) + len(graph.junctions)
    score = (
        len(graph.components)
        + len(graph.junctions)
        + len(process_edges)
        + max(out_degree.values(), default=0)
        + min(len(paths), 8)
        + crossing_count
        + len(instruments)
    )
    return ComplexityMetrics(
        component_count=len(graph.components),
        junction_count=len(graph.junctions),
        connection_count=len(graph.connections),
        process_edge_count=len(process_edges),
        signal_edge_count=len(signal_edges),
        instrument_count=len(instruments),
        max_process_out_degree=max(out_degree.values(), default=0),
        path_multiplicity=len(paths),
        crossing_count=crossing_count,
        label_density=label_density,
        route_length=route_length,
        score=score,
        band=_band(score),
    )


__all__ = ["ComplexityMetrics", "compute_complexity"]
