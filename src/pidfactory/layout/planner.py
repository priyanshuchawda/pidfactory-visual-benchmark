"""Topology-aware, deterministic component placement from layout hints."""

from __future__ import annotations

from pidfactory.domain.schema import ComponentType, DiagramGraph
from pidfactory.layout.geometry import Point, Rect

COMPONENT_SIZE: dict[ComponentType, tuple[float, float]] = {
    ComponentType.VESSEL: (110.0, 90.0),
    ComponentType.PUMP: (78.0, 58.0),
    ComponentType.VALVE: (66.0, 46.0),
    ComponentType.CONTROL_VALVE: (76.0, 50.0),
    ComponentType.EXCHANGER: (110.0, 66.0),
    ComponentType.INLET: (70.0, 44.0),
    ComponentType.OUTLET: (70.0, 44.0),
    ComponentType.PRESSURE_TRANSMITTER: (56.0, 44.0),
    ComponentType.CONTROLLER: (62.0, 44.0),
}


def _hints(graph: DiagramGraph) -> dict[str, tuple[float, float]]:
    raw = graph.metadata.get("layout_hints", {})
    if not isinstance(raw, dict):
        return {}
    result: dict[str, tuple[float, float]] = {}
    for key, value in raw.items():
        if isinstance(key, str) and isinstance(value, (list, tuple)) and len(value) == 2:
            result[key] = (float(value[0]), float(value[1]))
    return result


def _waypoints(graph: DiagramGraph) -> dict[str, tuple[tuple[float, float], ...]]:
    raw = graph.metadata.get("route_waypoints", {})
    if not isinstance(raw, dict):
        return {}
    result: dict[str, tuple[tuple[float, float], ...]] = {}
    for key, value in raw.items():
        if not isinstance(key, str) or not isinstance(value, (list, tuple)):
            continue
        points: list[tuple[float, float]] = []
        for item in value:
            if isinstance(item, (list, tuple)) and len(item) == 2:
                points.append((float(item[0]), float(item[1])))
        result[key] = tuple(points)
    return result


def is_mirrored(layout_key: str) -> bool:
    """Return whether a layout is the meaning-preserving mirrored variant."""
    return layout_key == "mirror"


def transform_y(y: float, canvas_height: float, layout_key: str) -> float:
    """Apply a layout-only vertical mirror."""
    return canvas_height - y if is_mirrored(layout_key) else y


def _process_degree(graph: DiagramGraph) -> dict[str, int]:
    """Count incident process connections per component for placement priority."""
    degree: dict[str, int] = {}
    for connection in graph.connections:
        if connection.kind.value != "process_pipe":
            continue
        for endpoint in (connection.source, connection.target):
            if endpoint.kind != "port":
                continue
            port = graph.port_map().get(endpoint.id)
            if port is not None:
                degree[port.component_id] = degree.get(port.component_id, 0) + 1
    return degree


def _placement_offsets() -> tuple[tuple[float, float], ...]:
    """Deterministic search offsets, preferring small vertical lane changes."""
    result: list[tuple[float, float]] = [(0.0, 0.0)]
    for step in range(1, 6):
        distance = step * 64.0
        result.extend(((0.0, distance), (0.0, -distance)))
    for step in range(1, 4):
        distance = step * 96.0
        result.extend(((distance, 0.0), (-distance, 0.0)))
    for vertical in (1.0, -1.0):
        for horizontal in (1.0, -1.0):
            result.append((horizontal * 160.0, vertical * 128.0))
    return tuple(result)


def plan_boxes(
    graph: DiagramGraph,
    *,
    canvas_width: float,
    canvas_height: float,
    layout_key: str = "base",
) -> dict[str, Rect]:
    """Place components from hints, resolving overlaps deterministically.

    Hint positions are retained when possible. Hub components (those with more
    incident process pipes) are placed first so that leaves — typically added by
    typed rewrites — move into a free lane instead of displacing the reviewed
    seed layout. Junction hints are treated as obstacles.
    """
    hints = _hints(graph)
    junction_obstacles = [
        hints[item.id]
        for item in sorted(graph.junctions, key=lambda value: value.id)
        if item.id in hints
    ]
    degree = _process_degree(graph)
    ordered = sorted(
        graph.components,
        key=lambda item: (-degree.get(item.id, 0), item.id),
    )
    boxes: dict[str, Rect] = {}
    for index, component in enumerate(ordered):
        width, height = COMPONENT_SIZE[component.type]
        if component.id in hints:
            base_x, base_y = hints[component.id]
        else:
            base_x = 160.0 + (index % 4) * 240.0
            base_y = 220.0 + (index // 4) * 150.0
        base_y = transform_y(base_y, canvas_height, layout_key)
        best: Rect | None = None
        for offset_x, offset_y in _placement_offsets():
            center_x = min(
                max(width / 2 + 8.0, base_x + offset_x),
                canvas_width - width / 2 - 8.0,
            )
            center_y = min(
                max(height / 2 + 8.0, base_y + offset_y),
                canvas_height - height / 2 - 8.0,
            )
            candidate = Rect(
                x=center_x - width / 2,
                y=center_y - height / 2,
                width=width,
                height=height,
            )
            if any(candidate.overlaps(other, padding=10.0) for other in boxes.values()):
                continue
            if any(
                candidate.overlaps(Rect(jx - 1.0, jy - 1.0, 2.0, 2.0), padding=14.0)
                for jx, jy in junction_obstacles
            ):
                continue
            best = candidate
            break
        boxes[component.id] = (
            best
            if best is not None
            else Rect(
                x=base_x - width / 2,
                y=base_y - height / 2,
                width=width,
                height=height,
            )
        )
    return boxes


def plan_junctions(
    graph: DiagramGraph,
    *,
    canvas_height: float,
    layout_key: str = "base",
) -> dict[str, Point]:
    """Return junction points using the same layout transform as components."""
    hints = _hints(graph)
    result: dict[str, Point] = {}
    for junction in sorted(graph.junctions, key=lambda item: item.id):
        center_x, center_y = hints.get(junction.id, (400.0, 330.0))
        result[junction.id] = Point(
            center_x,
            transform_y(center_y, canvas_height, layout_key),
        )
    return result


def pattern_waypoints(
    graph: DiagramGraph,
    *,
    canvas_height: float,
    layout_key: str = "base",
) -> dict[str, tuple[tuple[float, float], ...]]:
    """Return route waypoints with the layout transform applied."""
    result: dict[str, tuple[tuple[float, float], ...]] = {}
    for edge_id, points in _waypoints(graph).items():
        result[edge_id] = tuple((x, transform_y(y, canvas_height, layout_key)) for x, y in points)
    return result
