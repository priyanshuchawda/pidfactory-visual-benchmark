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


def _segments(points: tuple[Point, ...], edge_id: str, kind: EdgeKind) -> tuple[Segment, ...]:
    return tuple(
        Segment(edge_id=edge_id, kind=kind, start=first, end=second)
        for first, second in pairwise(points)
    )


def _segment_hits_box(segment: Segment, box: Rect) -> bool:
    """True when an axis-aligned segment passes through a component interior."""
    x0, x1 = sorted((segment.start.x, segment.end.x))
    y0, y1 = sorted((segment.start.y, segment.end.y))
    if abs(y0 - y1) < 1e-6:
        return (
            y0 > box.y + 1e-6
            and y0 < box.y + box.height - 1e-6
            and x1 > box.x + 1e-6
            and x0 < box.x + box.width - 1e-6
        )
    if abs(x0 - x1) < 1e-6:
        return (
            x0 > box.x + 1e-6
            and x0 < box.x + box.width - 1e-6
            and y1 > box.y + 1e-6
            and y0 < box.y + box.height - 1e-6
        )
    return False


def _route_candidates(
    start: Point,
    end: Point,
    kind: EdgeKind,
    canvas: Rect,
) -> tuple[tuple[Point, ...], ...]:
    """Generate deterministic orthogonal alternatives, shortest lane first."""
    default = _orthogonal_route(start, end, kind)
    candidates: list[tuple[Point, ...]] = [default]
    left, right = canvas.x + 24.0, canvas.x + canvas.width - 24.0
    top, bottom = canvas.y + 24.0, canvas.y + canvas.height - 24.0

    def add(points: list[Point]) -> None:
        clean = _dedupe(points)
        if len(clean) < 2:
            return
        if (
            all(left <= point.x <= right and top <= point.y <= bottom for point in clean)
            and clean not in candidates
        ):
            candidates.append(clean)

    add([start, Point(end.x, start.y), end])
    add([start, Point(start.x, end.y), end])
    for distance in (48.0, 96.0, 144.0, 200.0):
        for sign in (1.0, -1.0):
            lane_y = max(top, min(bottom, start.y + sign * distance))
            add([start, Point(start.x, lane_y), Point(end.x, lane_y), end])
            lane_y = max(top, min(bottom, end.y + sign * distance))
            add([start, Point(start.x, lane_y), Point(end.x, lane_y), end])
            lane_x = max(left, min(right, start.x + sign * distance))
            add([start, Point(lane_x, start.y), Point(lane_x, end.y), end])
            lane_x = max(left, min(right, end.x + sign * distance))
            add([start, Point(lane_x, start.y), Point(lane_x, end.y), end])
    return tuple(candidates[:41])


def _route_score(
    points: tuple[Point, ...],
    segments: tuple[Segment, ...],
    committed: tuple[Segment, ...],
    boxes: dict[str, Rect],
    declared_crossings: int,
) -> int:
    """Rank a candidate by box collisions, crossing preservation and length."""
    hits = sum(
        1 for segment in segments for box in boxes.values() if _segment_hits_box(segment, box)
    )
    crossings = len(compute_crossings((*committed, *segments), {}))
    length = sum(first.distance_to(second) for first, second in pairwise(points))
    return (
        240 * hits
        + 30 * max(0, declared_crossings - crossings)
        + int(length)
        + 6 * max(0, len(points) - 2)
    )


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

    raw_declared = graph.metadata.get("crossing_ids", [])
    raw_intent = graph.metadata.get("intended_crossing_count")
    declared_crossings = (
        raw_intent
        if isinstance(raw_intent, int) and raw_intent >= 0
        else (
            len([item for item in raw_declared if isinstance(item, str)])
            if isinstance(raw_declared, list)
            else 0
        )
    )

    for connection in sorted(graph.connections, key=lambda item: item.id):
        start = endpoint_point(graph, boxes, junctions, connection.source)
        end = endpoint_point(graph, boxes, junctions, connection.target)
        custom = waypoints.get(connection.id)
        if custom:
            points = _dedupe([start, *(Point(x, y) for x, y in custom), end])
        else:
            candidates = _route_candidates(start, end, connection.kind, canvas)
            committed = tuple(segments)
            points = min(
                candidates,
                key=lambda candidate: (
                    _route_score(
                        candidate,
                        _segments(candidate, connection.id, connection.kind),
                        committed,
                        boxes,
                        declared_crossings,
                    ),
                    candidates.index(candidate),
                ),
            )
        routes[connection.id] = points
        segments.extend(_segments(points, connection.id, connection.kind))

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


def reconcile_crossing_declarations(
    graph: DiagramGraph,
    geometry: GeometryIR,
) -> tuple[DiagramGraph, str]:
    """Declare exactly the non-junction crossings that the layout actually draws.

    Crossing markers are pure layout metadata: the legend defines them as
    non-connected line crossings, so adding or removing one cannot change an
    oracle answer. Seed motifs declare intended crossings, but a typed rewrite
    can introduce or remove intersections. Because this runs before question
    generation, stale declarations can be dropped safely.

    Returns ``(graph, status)`` where status is ``unchanged``, ``crossings_added``
    or ``crossings_removed``. The semantic graph hash never changes.
    """
    raw = graph.metadata.get("crossing_ids", [])
    declared = [item for item in raw if isinstance(item, str)] if isinstance(raw, list) else []
    actual = [crossing.id for crossing in geometry.crossings]
    if actual == declared:
        return graph, "unchanged"
    status = "crossings_removed" if len(actual) < len(declared) else "crossings_added"
    updated = graph.model_copy(update={"metadata": {**graph.metadata, "crossing_ids": actual}})
    return updated, status
