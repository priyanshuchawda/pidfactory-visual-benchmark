"""Orthogonal routing and geometry-IR construction from a semantic graph."""

from __future__ import annotations

from itertools import pairwise

from pidfactory.domain.schema import DiagramGraph, EdgeKind, Endpoint
from pidfactory.layout.geometry import (
    CrossingPoint,
    GeometryIR,
    LabelBox,
    Point,
    Rect,
    Segment,
    compute_crossings,
    estimate_text_width,
)
from pidfactory.layout.planner import (
    pattern_waypoints,
    plan_boxes,
    plan_junctions,
)


def _dedupe(points: list[Point]) -> tuple[Point, ...]:
    result: list[Point] = []
    for point in points:
        if not result or point.distance_to(result[-1]) > 1e-6:
            result.append(point)
    return tuple(result)


def endpoint_point(
    graph: DiagramGraph,
    boxes: dict[str, Rect],
    junction_points: dict[str, Point],
    endpoint: Endpoint,
) -> Point:
    """Resolve an endpoint to its rendered coordinate."""
    if endpoint.kind == "junction":
        if endpoint.id not in junction_points:
            raise ValueError(f"unknown junction endpoint: {endpoint.id}")
        return junction_points[endpoint.id]
    port = graph.port_map().get(endpoint.id)
    if port is None:
        raise ValueError(f"unknown port endpoint: {endpoint.id}")
    if port.component_id not in boxes:
        raise ValueError(f"unknown port owner: {port.component_id}")
    return boxes[port.component_id].port_point(port.side)


def _orthogonal_route(start: Point, end: Point, kind: EdgeKind) -> tuple[Point, ...]:
    if abs(start.y - end.y) < 1e-6:
        return _dedupe([start, end])
    if kind is EdgeKind.MEASUREMENT_LINK and abs(start.x - end.x) > 1e-6:
        middle_y = (start.y + end.y) / 2
        return _dedupe([start, Point(start.x, middle_y), Point(end.x, middle_y), end])
    middle_x = (start.x + end.x) / 2
    return _dedupe([start, Point(middle_x, start.y), Point(middle_x, end.y), end])


def build_geometry(
    graph: DiagramGraph,
    *,
    svg_width: int,
    svg_height: int,
    font_size: int,
    layout_key: str = "base",
) -> GeometryIR:
    """Build the complete geometry IR for one graph and layout variant."""
    canvas = Rect(0.0, 0.0, float(svg_width), float(svg_height))
    boxes = plan_boxes(
        graph,
        canvas_width=float(svg_width),
        canvas_height=float(svg_height),
        layout_key=layout_key,
    )
    junctions = plan_junctions(
        graph,
        canvas_height=float(svg_height),
        layout_key=layout_key,
    )
    waypoints = pattern_waypoints(
        graph,
        canvas_height=float(svg_height),
        layout_key=layout_key,
    )

    routes: dict[str, tuple[Point, ...]] = {}
    segments: list[Segment] = []
    port_points: dict[str, Point] = {}
    for port in graph.port_map().values():
        port_points[port.id] = endpoint_point(
            graph, boxes, junctions, Endpoint(kind="port", id=port.id)
        )

    for connection in sorted(graph.connections, key=lambda item: item.id):
        start = endpoint_point(graph, boxes, junctions, connection.source)
        end = endpoint_point(graph, boxes, junctions, connection.target)
        custom = waypoints.get(connection.id)
        if custom:
            points = _dedupe([start, *(Point(x, y) for x, y in custom), end])
        else:
            points = _orthogonal_route(start, end, connection.kind)
        routes[connection.id] = points
        for first, second in pairwise(points):
            segments.append(
                Segment(
                    edge_id=connection.id,
                    kind=connection.kind,
                    start=first,
                    end=second,
                )
            )

    labels: list[LabelBox] = []
    for component in sorted(graph.components, key=lambda item: item.id):
        box = boxes[component.id]
        width = estimate_text_width(component.tag, font_size)
        labels.append(
            LabelBox(
                text=component.tag,
                rect=Rect(box.center.x - width / 2, box.y - 25, width, 18),
                owner_id=component.id,
            )
        )
    for junction in sorted(graph.junctions, key=lambda item: item.id):
        point = junctions[junction.id]
        width = estimate_text_width(junction.tag, font_size)
        labels.append(
            LabelBox(
                text=junction.tag,
                rect=Rect(point.x - width / 2, point.y - 30, width, 18),
                owner_id=junction.id,
            )
        )

    raw_crossings = compute_crossings(tuple(segments), junctions)
    declared = graph.metadata.get("crossing_ids", [])
    declared_ids = (
        [item for item in declared if isinstance(item, str)] if isinstance(declared, list) else []
    )
    crossings: list[CrossingPoint] = []
    for index, crossing in enumerate(raw_crossings):
        crossing_id = declared_ids[index] if index < len(declared_ids) else crossing.id
        crossings.append(
            CrossingPoint(
                id=crossing_id,
                point=crossing.point,
                edge_ids=crossing.edge_ids,
            )
        )

    return GeometryIR(
        canvas=canvas,
        component_boxes=boxes,
        junction_points=junctions,
        port_points=port_points,
        routes=routes,
        segments=tuple(segments),
        labels=tuple(labels),
        crossings=tuple(crossings),
    )
