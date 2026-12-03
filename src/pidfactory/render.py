"""Deterministic SVG drawing and PNG rasterization.

The renderer consumes only the semantic graph and the geometry IR. It owns its
symbols and legend (original educational glyphs), and never copies standard
figures. The SVG is written with stable element ordering and stable ``data-*``
IDs so saved bytes can be verified independently of renderer intent.

Two profiles share the same graph and layout:

``benchmark_clean``
    Model-facing image. Compact neutral legend, no pattern/seed/difficulty/
    answer metadata, no long captions inside glyphs.

``audit_preview``
    Separate diagnostic asset. Adds generator annotations and optional debug
    overlays (port IDs, edge IDs); it is never sent to an evaluated model.
"""

from __future__ import annotations

from itertools import pairwise
from typing import Literal
from xml.etree import ElementTree

import cairosvg
import svgwrite

from pidfactory.canonical import canonical_hash
from pidfactory.domain.schema import ComponentType, DiagramGraph, EdgeKind
from pidfactory.domain.symbol_legend import (
    EDGE_STYLE,
    LEGEND_TEXT,
    SYMBOL_LEGEND_VERSION,
)
from pidfactory.errors import RenderError
from pidfactory.layout.framing import ViewBox, compute_content_view_box
from pidfactory.layout.geometry import CrossingPoint, GeometryIR, Point, Rect

RenderProfile = Literal["benchmark_clean", "audit_preview"]
RENDER_PROFILES: tuple[RenderProfile, ...] = ("benchmark_clean", "audit_preview")

SAFETY_NOTICE = "SYNTHETIC — NOT FOR ENGINEERING USE"
COMPACT_LEGEND: tuple[str, ...] = (
    "Solid: process pipe   Dotted: measurement   Dashed: control signal",
    "Filled dot: junction   Open marker: crossing (not connected)",
    "Different line styles remain separate at intersections",
    "Double bar: off-page process boundary (pipe ends at outer bar)",
)


def _stroke_for(kind: EdgeKind) -> tuple[str, float, str]:
    style = EDGE_STYLE[kind]
    return (
        str(style["stroke"]),
        float(str(style["width"])),
        str(style["dasharray"]),
    )


def _add_polyline(
    drawing: svgwrite.Drawing,
    points: tuple[Point, ...],
    kind: EdgeKind,
    edge_id: str,
) -> None:
    color, width, dash = _stroke_for(kind)
    attributes: dict[str, object] = {
        "fill": "none",
        "stroke": color,
        "stroke-width": width,
        "stroke-linejoin": "round",
        "stroke-linecap": "round",
        **{"data-role": "edge", "data-id": edge_id},
    }
    if dash:
        attributes["stroke-dasharray"] = dash
    drawing.add(
        drawing.polyline(
            [(point.x, point.y) for point in points],
            **attributes,
        )
    )


def _add_arrow(
    drawing: svgwrite.Drawing,
    start: Point,
    end: Point,
    *,
    head_length: float = 11.0,
    half_width: float = 5.0,
) -> None:
    dx, dy = end.x - start.x, end.y - start.y
    length = (dx * dx + dy * dy) ** 0.5
    if length < 1e-6:
        return
    ux, uy = dx / length, dy / length
    px, py = -uy, ux
    tip = end
    base_x = tip.x - ux * head_length
    base_y = tip.y - uy * head_length
    points = [
        (tip.x, tip.y),
        (base_x + px * half_width, base_y + py * half_width),
        (base_x - px * half_width, base_y - py * half_width),
    ]
    drawing.add(drawing.polygon(points, fill="#111827", **{"data-role": "arrow"}))


def _terminal_attachment(component_type: ComponentType, box: Rect) -> tuple[Point, float, str]:
    """Return the visible bar that a terminal's process line must touch.

    A double bar is an off-page process boundary. The *outer* bar is the public
    attachment point and is always placed on the declared process port side:
    right for an inlet, left for an outlet. The thin inner bar sits further
    inside the symbol. This keeps the visible stroke and the logical port
    anchor identical instead of relying on an invisible box boundary.
    """
    if component_type is ComponentType.INLET:
        outer_x = box.x + box.width
        inner_x = outer_x - 6.0
        side = "right"
    elif component_type is ComponentType.OUTLET:
        outer_x = box.x
        inner_x = outer_x + 6.0
        side = "left"
    else:  # pragma: no cover - guarded by callers
        raise RenderError("unknown_terminal_type", f"Not a terminal: {component_type}")
    return Point(outer_x, box.center.y), inner_x, side


def _component_symbol(
    drawing: svgwrite.Drawing,
    component_type: ComponentType,
    box: Rect,
    component_id: str,
    *,
    orientation: int = 0,
) -> None:
    """Draw an original simplified glyph with no text inside its interior."""
    rendered_bounds = box
    if orientation in {90, 270}:
        box = Rect(
            box.center.x - box.height / 2, box.center.y - box.width / 2, box.height, box.width
        )
    cx, cy = box.center.x, box.center.y
    left, top = box.x, box.y
    stroke = "#111827"
    common: dict[str, object] = {
        "fill": "#f8fafc",
        "stroke": stroke,
        "stroke-width": 2.0,
    }
    glyph_attrs: dict[str, object] = {
        "data-role": "glyph",
        "data-id": component_id,
        "data-box": ",".join(f"{value:g}" for value in rendered_bounds.as_list()),
    }
    if orientation:
        glyph_attrs["transform"] = f"rotate({orientation},{cx:g},{cy:g})"
    if component_type in {ComponentType.INLET, ComponentType.OUTLET}:
        anchor, _inner_x, side = _terminal_attachment(component_type, box)
        glyph_attrs["data-terminal-anchor"] = f"{anchor.x:g},{anchor.y:g}"
        glyph_attrs["data-terminal-side"] = side
    glyph = drawing.g(**glyph_attrs)

    if component_type is ComponentType.COLUMN:
        glyph.add(drawing.rect((left, top), (box.width, box.height), rx=12, ry=12, **common))
        for fraction in (0.18, 0.34, 0.50, 0.66, 0.82):
            y = top + box.height * fraction
            glyph.add(
                drawing.line(
                    (left + 8, y),
                    (left + box.width - 8, y),
                    stroke=stroke,
                    stroke_width=1.0,
                    **{"data-role": "column-tray"},
                )
            )
    elif component_type is ComponentType.VESSEL:
        glyph.add(drawing.rect((left, top), (box.width, box.height), rx=18, ry=18, **common))
        glyph.add(
            drawing.line(
                (left + 10, top + 18),
                (left + box.width - 10, top + 18),
                stroke=stroke,
                stroke_width=1,
                **{"data-role": "glyph-detail"},
            )
        )
    elif component_type is ComponentType.PUMP:
        glyph.add(drawing.circle((cx, cy), box.width / 2.4, **common))
        glyph.add(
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
        glyph.add(drawing.polygon([(left, top), (left, top + box.height), (cx, cy)], **common))
        glyph.add(
            drawing.polygon(
                [(left + box.width, top), (left + box.width, top + box.height), (cx, cy)],
                **common,
            )
        )
        if component_type is ComponentType.CONTROL_VALVE:
            glyph.add(
                drawing.rect(
                    (cx - 11, top - 14),
                    (22, 12),
                    fill="#dbeafe",
                    stroke="#2563eb",
                    stroke_width=1.5,
                )
            )
    elif component_type is ComponentType.EXCHANGER:
        glyph.add(drawing.rect((left, top), (box.width, box.height), rx=8, ry=8, **common))
        # Original, simplified dual-circuit exchanger glyph: the solid process
        # pass and amber utility pass are visually separate inside the shell.
        # They indicate two isolated circuits, not heat-transfer performance.
        glyph.add(
            drawing.line(
                (left + 12, cy - 10),
                (left + box.width - 12, cy - 10),
                stroke="#111827",
                stroke_width=2.0,
                **{"data-role": "glyph-detail", "data-circuit": "process"},
            )
        )
        glyph.add(
            drawing.polyline(
                points=[
                    (left + box.width * 0.3, cy + 17),
                    (left + box.width * 0.3, cy + 5),
                    (left + box.width * 0.7, cy + 5),
                    (left + box.width * 0.7, cy + 17),
                ],
                fill="none",
                stroke="#b45309",
                stroke_width=2.0,
                **{"data-role": "glyph-detail", "data-circuit": "utility"},
            )
        )
    elif component_type in {ComponentType.INLET, ComponentType.OUTLET}:
        anchor, inner_x, _side = _terminal_attachment(component_type, box)
        glyph.add(
            drawing.line(
                (anchor.x, top),
                (anchor.x, top + box.height),
                stroke=stroke,
                stroke_width=3,
                **{
                    "data-role": "terminal-bar",
                    "data-id": component_id,
                    "data-terminal-kind": "outer",
                },
            )
        )
        glyph.add(
            drawing.line(
                (inner_x, top),
                (inner_x, top + box.height),
                stroke=stroke,
                stroke_width=1.2,
                **{
                    "data-role": "terminal-bar",
                    "data-id": component_id,
                    "data-terminal-kind": "inner",
                },
            )
        )
    elif component_type is ComponentType.PRESSURE_TRANSMITTER:
        glyph.add(drawing.circle((cx, cy), min(box.width, box.height) / 2.2, **common))
        glyph.add(
            drawing.line(
                (cx - 8, cy),
                (cx + 8, cy),
                stroke=stroke,
                stroke_width=1.4,
                **{"data-role": "glyph-detail"},
            )
        )
    elif component_type is ComponentType.CONTROLLER:
        glyph.add(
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
    drawing.add(glyph)


def _draw_crossing(
    drawing: svgwrite.Drawing, crossing: CrossingPoint, profile: RenderProfile
) -> None:
    x, y = crossing.point.x, crossing.point.y
    if profile == "benchmark_clean":
        # Neutral convention: an open marker breaks one line visually. A filled
        # dot elsewhere always means a real junction. No answer-coloured marker.
        drawing.add(
            drawing.circle(
                (x, y),
                6,
                fill="#ffffff",
                stroke="#64748b",
                stroke_width=1.2,
                **{"data-role": "crossing", "data-id": crossing.id},
            )
        )
    else:
        # Audit/simple-control convention retained for diagnostics only.
        for second in (-1, 1):
            drawing.add(
                drawing.line(
                    (x - 7, y + 7 * second),
                    (x + 7, y - 7 * second),
                    stroke="#dc2626",
                    stroke_width=2.2,
                    **{"data-role": "crossing", "data-id": crossing.id},
                )
            )


def render_svg(
    graph: DiagramGraph,
    geometry: GeometryIR,
    *,
    svg_width: int,
    svg_height: int,
    font_size: int,
    profile: RenderProfile = "benchmark_clean",
    debug_overlays: bool = False,
    view_box: ViewBox | None = None,
    png_width: int = 1600,
    png_height: int = 1000,
) -> str:
    """Render the drawing to a deterministic SVG string."""
    if profile not in RENDER_PROFILES:
        raise RenderError("unknown_render_profile", f"Unsupported profile: {profile!r}")
    frame = view_box or compute_content_view_box(
        geometry, png_width=png_width, png_height=png_height
    )
    drawing = svgwrite.Drawing(
        size=(svg_width, svg_height),
        viewBox=frame.as_svg(),
        debug=False,
    )
    drawing.add(drawing.rect((frame.x, frame.y), (frame.width, frame.height), fill="#ffffff"))

    drawing.add(
        drawing.text(
            SAFETY_NOTICE,
            (frame.x + 20, frame.y + 24),
            fill="#7f1d1d",
            font_size=11,
            font_family="DejaVu Sans, Arial, sans-serif",
        )
    )

    if profile == "audit_preview":
        drawing.add(
            drawing.text(
                f"pattern={graph.pattern_id.value}  profile={graph.profile}  "
                f"legend={SYMBOL_LEGEND_VERSION}",
                (frame.x + 20, frame.y + 42),
                fill="#475569",
                font_size=11,
                font_family="DejaVu Sans, Arial, sans-serif",
            )
        )

    for connection in sorted(graph.connections, key=lambda item: item.id):
        points = geometry.routes.get(connection.id)
        if points:
            _add_polyline(drawing, points, connection.kind, connection.id)

    for connection in sorted(graph.connections, key=lambda item: item.id):
        if connection.kind not in {EdgeKind.PROCESS_PIPE, EdgeKind.UTILITY_PIPE}:
            continue
        points = geometry.routes.get(connection.id, ())
        if len(points) < 2:
            continue
        segments = tuple(pairwise(points))
        before, last = max(segments, key=lambda segment: segment[0].distance_to(segment[1]))
        segment_length = before.distance_to(last)
        if segment_length >= 3:
            # Keep direction visible even on short inline-equipment spans.
            # Scale the arrowhead to the available segment instead of silently
            # omitting the direction cue for compact routes.
            head_length = min(11.0, segment_length * 0.65)
            half_width = min(5.0, head_length * 0.45)
            fraction = 0.5 + head_length / (2 * segment_length) if segment_length <= 24 else 0.62
            arrow_tip = Point(
                before.x + (last.x - before.x) * fraction,
                before.y + (last.y - before.y) * fraction,
            )
            _add_arrow(
                drawing,
                before,
                arrow_tip,
                head_length=head_length,
                half_width=half_width,
            )

    for component in sorted(graph.components, key=lambda item: item.id):
        _component_symbol(
            drawing,
            component.type,
            geometry.component_boxes[component.id],
            component.id,
            orientation=component.orientation,
        )

    # Invisible, stable port anchors let the verifier check that every saved
    # edge terminates on the intended declared port.
    for port in sorted(graph.port_map().values(), key=lambda item: item.id):
        point = geometry.port_points[port.id]
        drawing.add(
            drawing.circle(
                (point.x, point.y),
                0.1,
                fill="none",
                stroke="none",
                **{"data-role": "port", "data-id": port.id},
            )
        )

    for junction in sorted(graph.junctions, key=lambda item: item.id):
        point = geometry.junction_points[junction.id]
        drawing.add(
            drawing.circle(
                (point.x, point.y),
                6,
                fill="#111827",
                **{"data-role": "junction", "data-id": junction.id},
            )
        )

    for crossing in geometry.crossings:
        _draw_crossing(drawing, crossing, profile)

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
                **{"data-role": "label", "data-id": label.owner_id},
            )
        )

    if debug_overlays and profile == "audit_preview":
        for port_id, point in sorted(geometry.port_points.items()):
            drawing.add(
                drawing.text(
                    port_id,
                    (point.x + 4, point.y - 4),
                    fill="#7c3aed",
                    font_size=9,
                    font_family="DejaVu Sans, Arial, sans-serif",
                    **{"data-role": "debug-port"},
                )
            )
        for edge_id, points in sorted(geometry.routes.items()):
            if points:
                middle = points[len(points) // 2]
                drawing.add(
                    drawing.text(
                        edge_id,
                        (middle.x + 3, middle.y + 12),
                        fill="#7c3aed",
                        font_size=9,
                        font_family="DejaVu Sans, Arial, sans-serif",
                        **{"data-role": "debug-edge"},
                    )
                )

    has_utility = any(item.kind is EdgeKind.UTILITY_PIPE for item in graph.connections)
    legend_lines = COMPACT_LEGEND if profile == "benchmark_clean" else LEGEND_TEXT
    if has_utility:
        legend_lines = (*legend_lines, "Amber dash-dot: utility circuit")
    legend_y = frame.y + frame.height - 16 * len(legend_lines) - 12
    drawing.add(
        drawing.line(
            (frame.x + 20, legend_y - 10),
            (frame.x + frame.width - 20, legend_y - 10),
            stroke="#cbd5e1",
            stroke_width=1,
            **{"data-role": "title-divider"},
        )
    )
    for index, text in enumerate(legend_lines):
        drawing.add(
            drawing.text(
                text,
                (frame.x + 20, legend_y + index * 16),
                fill="#334155",
                font_size=10 if profile == "benchmark_clean" else 11,
                font_family="DejaVu Sans, Arial, sans-serif",
                **{"data-role": "legend-text"},
            )
        )

    sheet_id = f"SHEET-{canonical_hash(graph.id)[:6].upper()}"
    drawing.add(
        drawing.text(
            sheet_id,
            (frame.x + frame.width - 20, frame.y + frame.height - 16),
            fill="#475569",
            font_size=10,
            font_family="DejaVu Sans, Arial, sans-serif",
            text_anchor="end",
            **{"data-role": "sheet-id"},
        )
    )

    swatch_x = frame.x + frame.width - 210
    legend_kinds = [EdgeKind.PROCESS_PIPE, EdgeKind.MEASUREMENT_LINK, EdgeKind.CONTROL_SIGNAL]
    if has_utility:
        legend_kinds.append(EdgeKind.UTILITY_PIPE)
    for index, kind in enumerate(legend_kinds):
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


def parse_view_box(svg_text: str) -> ViewBox:
    """Read the saved SVG viewBox; framing is part of the persisted bytes."""
    root = parse_svg(svg_text)
    parts = (root.get("viewBox") or "").replace(",", " ").split()
    if len(parts) != 4:
        raise RenderError("svg_view_box_invalid", "Saved SVG has no valid viewBox")
    try:
        values = tuple(float(part) for part in parts)
    except ValueError as exc:
        raise RenderError("svg_view_box_invalid", "Saved SVG viewBox is not numeric") from exc
    if values[2] <= 0 or values[3] <= 0:
        raise RenderError("svg_view_box_invalid", "Saved SVG viewBox has nonpositive extent")
    return ViewBox(*values)


__all__ = [
    "RENDER_PROFILES",
    "RenderProfile",
    "parse_svg",
    "parse_view_box",
    "render_png",
    "render_svg",
]
