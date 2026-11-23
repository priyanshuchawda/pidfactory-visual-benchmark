"""Deterministic component placement from pattern layout hints."""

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


def plan_boxes(
    graph: DiagramGraph,
    *,
    canvas_width: float,
    canvas_height: float,
    layout_key: str = "base",
) -> dict[str, Rect]:
    """Place components from hints, falling back to a deterministic grid."""
    hints = _hints(graph)
    boxes: dict[str, Rect] = {}
    for index, component in enumerate(sorted(graph.components, key=lambda item: item.id)):
        width, height = COMPONENT_SIZE[component.type]
        if component.id in hints:
            center_x, center_y = hints[component.id]
            center_y = transform_y(center_y, canvas_height, layout_key)
        else:
            center_x = 160.0 + (index % 4) * 240.0
            center_y = 220.0 + (index // 4) * 150.0
            center_y = transform_y(center_y, canvas_height, layout_key)
        boxes[component.id] = Rect(
            x=center_x - width / 2,
            y=center_y - height / 2,
            width=width,
            height=height,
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
