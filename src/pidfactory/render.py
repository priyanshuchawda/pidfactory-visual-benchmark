"""Deterministic SVG drawing and PNG rasterization.

The renderer consumes only the semantic graph and the geometry IR. It owns its
symbols and legend (original educational glyphs), and never copies standard
figures. The SVG is written with stable element ordering so its bytes are
reproducible for a fixed graphics stack.
"""

from __future__ import annotations

from xml.etree import ElementTree

import cairosvg
import svgwrite

from pidfactory.domain.schema import ComponentType, DiagramGraph, EdgeKind
from pidfactory.domain.symbol_legend import (
    COMPONENT_CAPTION,
    EDGE_STYLE,
    LEGEND_TEXT,
    SYMBOL_LEGEND_VERSION,
)
from pidfactory.errors import RenderError
from pidfactory.layout.geometry import CrossingPoint, GeometryIR, Point, Rect


def _stroke_for(kind: EdgeKind) -> tuple[str, float, str]:
    style = EDGE_STYLE[kind]
    return (
        str(style["stroke"]),
        float(str(style["width"])),
        str(style["dasharray"]),
    )


def _add_polyline(drawing: svgwrite.Drawing, points: tuple[Point, ...], kind: EdgeKind) -> None:
    color, width, dash = _stroke_for(kind)
    attributes: dict[str, object] = {
        "fill": "none",
        "stroke": color,
        "stroke-width": width,
        "stroke-linejoin": "round",
        "stroke-linecap": "round",
    }
    if dash:
        attributes["stroke-dasharray"] = dash
    drawing.add(
        drawing.polyline(
            [(point.x, point.y) for point in points],
            **attributes,
        )
    )


def _add_arrow(drawing: svgwrite.Drawing, start: Point, end: Point) -> None:
    dx, dy = end.x - start.x, end.y - start.y
    length = (dx * dx + dy * dy) ** 0.5
    if length < 1e-6:
        return
    ux, uy = dx / length, dy / length
    px, py = -uy, ux
    tip = end
    base_x = tip.x - ux * 11
    base_y = tip.y - uy * 11
    points = [
        (tip.x, tip.y),
        (base_x + px * 5, base_y + py * 5),
        (base_x - px * 5, base_y - py * 5),
    ]
    drawing.add(drawing.polygon(points, fill="#111827"))


def _component_symbol(
    drawing: svgwrite.Drawing,
    component_type: ComponentType,
    box: Rect,
    tag: str,
) -> None:
    cx, cy = box.center.x, box.center.y
    left, top = box.x, box.y
    stroke = "#111827"
    common: dict[str, object] = {
        "fill": "#f8fafc",
        "stroke": stroke,
        "stroke-width": 2.0,
    }
    if component_type is ComponentType.VESSEL:
        drawing.add(
            drawing.rect(
                (left, top),
                (box.width, box.height),
                rx=18,
                ry=18,
                **common,
            )
        )
        drawing.add(
            drawing.line(
                (left + 10, top + 18),
                (left + box.width - 10, top + 18),
                stroke=stroke,
                stroke_width=1,
            )
        )
    elif component_type is ComponentType.PUMP:
        drawing.add(drawing.circle((cx, cy), box.width / 2.4, **common))
        drawing.add(
            drawing.polygon(
                [
                    (cx - box.width / 6, cy - box.height / 5),
                    (cx - box.width / 6, cy + box.height / 5),
                    (cx + box.width / 5, cy),
                ],
                fill=stroke,
            )
        )
    elif component_type in {ComponentType.VALVE, ComponentType.CONTROL_VALVE}:
        drawing.add(
            drawing.polygon(
                [
                    (left, top),
                    (left, top + box.height),
                    (cx, cy),
                ],
                **common,
            )
        )
        drawing.add(
            drawing.polygon(
                [
                    (left + box.width, top),
                    (left + box.width, top + box.height),
                    (cx, cy),
                ],
                **common,
            )
        )
        if component_type is ComponentType.CONTROL_VALVE:
            drawing.add(
                drawing.rect(
                    (cx - 11, top - 14),
                    (22, 12),
                    fill="#dbeafe",
                    stroke="#2563eb",
                    stroke_width=1.5,
                )
            )
    elif component_type is ComponentType.EXCHANGER:
        drawing.add(drawing.rect((left, top), (box.width, box.height), rx=8, ry=8, **common))
        drawing.add(drawing.circle((cx, cy), min(box.width, box.height) / 3, **common))
    elif component_type in {ComponentType.INLET, ComponentType.OUTLET}:
        drawing.add(drawing.rect((left, top), (box.width, box.height), rx=4, ry=4, **common))
    elif component_type is ComponentType.PRESSURE_TRANSMITTER:
        drawing.add(drawing.circle((cx, cy), min(box.width, box.height) / 2.2, **common))
    elif component_type is ComponentType.CONTROLLER:
        drawing.add(
            drawing.polygon(
                [
                    (left + 10, top),
                    (left + box.width - 10, top),
                    (left + box.width, cy),
                    (left + box.width - 10, top + box.height),
                    (left + 10, top + box.height),
                    (left, cy),
                ],
                **common,
            )
        )
    drawing.add(
        drawing.text(
            COMPONENT_CAPTION[component_type],
            (cx, cy + 4),
            fill="#0f172a",
            font_size=10,
            font_family="DejaVu Sans, Arial, sans-serif",
            text_anchor="middle",
        )
    )
    _ = tag


def render_svg(
    graph: DiagramGraph,
    geometry: GeometryIR,
    *,
    svg_width: int,
    svg_height: int,
    font_size: int,
) -> str:
    """Render the drawing to a deterministic SVG string."""
    drawing = svgwrite.Drawing(
        size=(svg_width, svg_height),
        viewBox=f"0 0 {svg_width} {svg_height}",
        debug=False,
    )
    drawing.add(
        drawing.rect(
            (0, 0),
            (svg_width, svg_height),
            fill="#ffffff",
        )
    )

    drawing.add(
        drawing.text(
            "SYNTHETIC P&ID — NOT FOR ENGINEERING USE",
            (24, 34),
            fill="#b91c1c",
            font_size=font_size + 2,
            font_family="DejaVu Sans, Arial, sans-serif",
            font_weight="bold",
        )
    )
    drawing.add(
        drawing.text(
            f"pattern={graph.pattern_id.value}  profile={graph.profile}  legend={SYMBOL_LEGEND_VERSION}",
            (24, 56),
            fill="#475569",
            font_size=11,
            font_family="DejaVu Sans, Arial, sans-serif",
        )
    )

    for connection in sorted(graph.connections, key=lambda item: item.id):
        points = geometry.routes.get(connection.id)
        if points:
            _add_polyline(drawing, points, connection.kind)

    for connection in sorted(graph.connections, key=lambda item: item.id):
        if connection.kind is not EdgeKind.PROCESS_PIPE:
            continue
        points = geometry.routes.get(connection.id, ())
        if len(points) < 2:
            continue
        last = points[-1]
        before = points[-2]
        if before.distance_to(last) > 24:
            fraction = 0.62
            arrow_tip = Point(
                before.x + (last.x - before.x) * fraction,
                before.y + (last.y - before.y) * fraction,
            )
            _add_arrow(drawing, before, arrow_tip)

    for component in sorted(graph.components, key=lambda item: item.id):
        box = geometry.component_boxes[component.id]
        _component_symbol(drawing, component.type, box, component.tag)

    for junction in sorted(graph.junctions, key=lambda item: item.id):
        point = geometry.junction_points[junction.id]
        drawing.add(
            drawing.circle(
                (point.x, point.y),
                6,
                fill="#111827",
                **{"data-role": "junction"},
            )
        )

    crossing: CrossingPoint
    for crossing in geometry.crossings:
        x, y = crossing.point.x, crossing.point.y
        drawing.add(
            drawing.line(
                (x - 7, y - 7),
                (x + 7, y + 7),
                stroke="#dc2626",
                stroke_width=2.2,
                **{"data-role": "crossing"},
            )
        )
        drawing.add(
            drawing.line(
                (x - 7, y + 7),
                (x + 7, y - 7),
                stroke="#dc2626",
                stroke_width=2.2,
                **{"data-role": "crossing"},
            )
        )

    for label in geometry.labels:
        drawing.add(
            drawing.text(
                label.text,
                (label.rect.x + label.rect.width / 2, label.rect.y + label.rect.height - 3),
                fill="#0f172a",
                font_size=font_size,
                font_family="DejaVu Sans, Arial, sans-serif",
                font_weight="bold",
                text_anchor="middle",
            )
        )

    legend_y = svg_height - 16 * len(LEGEND_TEXT) - 12
    drawing.add(
        drawing.line(
            (24, legend_y - 10),
            (svg_width - 24, legend_y - 10),
            stroke="#cbd5e1",
            stroke_width=1,
        )
    )
    for index, text in enumerate(LEGEND_TEXT):
        drawing.add(
            drawing.text(
                text,
                (24, legend_y + index * 16),
                fill="#334155",
                font_size=11,
                font_family="DejaVu Sans, Arial, sans-serif",
            )
        )

    swatch_x = svg_width - 210
    for index, kind in enumerate(
        (EdgeKind.PROCESS_PIPE, EdgeKind.MEASUREMENT_LINK, EdgeKind.CONTROL_SIGNAL)
    ):
        color, width, dash = _stroke_for(kind)
        attrs: dict[str, object] = {
            "stroke": color,
            "stroke-width": width,
            **{"data-role": "legend-swatch"},
        }
        if dash:
            attrs["stroke-dasharray"] = dash
        drawing.add(
            drawing.line(
                (swatch_x, legend_y + index * 16 - 4),
                (swatch_x + 34, legend_y + index * 16 - 4),
                **attrs,
            )
        )
    return str(drawing.tostring())


def render_png(svg_text: str, *, width: int, height: int) -> bytes:
    """Rasterize SVG bytes to PNG with a fixed output size."""
    try:
        return bytes(
            cairosvg.svg2png(
                bytestring=svg_text.encode("utf-8"),
                output_width=width,
                output_height=height,
            )
        )
    except Exception as exc:  # pragma: no cover - depends on native Cairo stack
        raise RenderError(
            "png_rasterization_failed",
            "Could not rasterize SVG; verify Cairo native libraries via `pidfactory doctor`.",
            {"detail": str(exc)[:300]},
        ) from exc


def parse_svg(svg_text: str) -> ElementTree.Element:
    """Parse SVG text with an independent XML parser."""
    try:
        return ElementTree.fromstring(svg_text)
    except ElementTree.ParseError as exc:
        raise RenderError(
            "svg_parse_failed", "Renderer produced invalid SVG.", {"detail": str(exc)}
        ) from exc
