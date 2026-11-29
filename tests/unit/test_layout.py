"""Topology-aware placement and obstacle-aware routing invariants."""

from __future__ import annotations

from pidfactory.domain.grammar import choose_rewrite_steps, compose_graph_detailed
from pidfactory.domain.patterns import LEGACY_PATTERNS
from pidfactory.domain.schema import EdgeKind, PatternId
from pidfactory.layout.geometry import Point, Rect, collinear_overlap
from pidfactory.layout.routing import (
    _route_candidates,
    _route_score,
    _segment_hits_box,
    _segments,
    build_geometry,
    reconcile_crossing_declarations,
)
from pidfactory.pipeline import prepare_graph_geometry


def test_rewritten_layouts_have_no_component_overlaps() -> None:
    for pattern in LEGACY_PATTERNS:
        for attempt in range(4):
            graph = compose_graph_detailed(
                pattern, seed=42, attempt_index=attempt, rewrite_steps=3
            ).graph
            geometry = build_geometry(graph, svg_width=1200, svg_height=750, font_size=14)
            boxes = list(geometry.component_boxes.values())
            for index, first in enumerate(boxes):
                for second in boxes[index + 1 :]:
                    assert not first.overlaps(second, padding=1.0), (pattern, attempt)


def test_adaptive_stubs_avoid_short_gaps_and_neighbour_boxes() -> None:
    """Regression for stub overshoot and junction fan-out lane reuse."""
    for pattern, attempt in ((PatternId.TRANSFER, 5), (PatternId.MEASUREMENT_CONTROL, 3)):
        steps = choose_rewrite_steps(42, attempt, 1, 3)
        graph = compose_graph_detailed(
            pattern, seed=42, attempt_index=attempt, rewrite_steps=steps
        ).graph
        geometry = build_geometry(graph, svg_width=1200, svg_height=750, font_size=14)
        for segment in geometry.segments:
            for box in geometry.component_boxes.values():
                assert not _segment_hits_box(segment, box), (pattern, segment.edge_id)
        for index, first in enumerate(geometry.segments):
            for second in geometry.segments[index + 1 :]:
                if first.edge_id == second.edge_id:
                    continue
                assert not collinear_overlap(first, second), (
                    pattern,
                    first.edge_id,
                    second.edge_id,
                )


def test_route_score_prefers_lane_that_avoids_component() -> None:
    start, end = Point(150.0, 300.0), Point(750.0, 300.0)
    blocker = Rect(400.0, 255.0, 100.0, 90.0)
    canvas = Rect(0.0, 0.0, 900.0, 600.0)
    candidates = _route_candidates(start, end, EdgeKind.PROCESS_PIPE, canvas)
    assert candidates
    scored = [
        (
            _route_score(
                candidate,
                _segments(candidate, "L001", EdgeKind.PROCESS_PIPE),
                (),
                {"B1": blocker},
                0,
            ),
            index,
            candidate,
        )
        for index, candidate in enumerate(candidates)
    ]
    _, _, best = min(scored, key=lambda item: (item[0], item[1]))
    assert all(
        not _segment_hits_box(segment, blocker)
        for segment in _segments(best, "L001", EdgeKind.PROCESS_PIPE)
    )


def test_crossing_reconciliation_adds_and_removes_markers() -> None:
    graph = compose_graph_detailed(
        PatternId.TRANSFER, seed=42, attempt_index=0, rewrite_steps=2
    ).graph
    geometry = build_geometry(graph, svg_width=1200, svg_height=750, font_size=14)
    updated, status = reconcile_crossing_declarations(graph, geometry)
    assert status == "unchanged"
    assert updated is graph

    forged = graph.model_copy(
        update={"metadata": {**graph.metadata, "crossing_ids": ["X-STALE-1", "X-STALE-2"]}}
    )
    repaired, status = reconcile_crossing_declarations(forged, geometry)
    assert status == "crossings_removed"
    assert repaired.metadata["crossing_ids"] == [item.id for item in geometry.crossings]


def test_prepare_and_render_are_geometry_stable() -> None:
    graph = compose_graph_detailed(
        PatternId.CROSSING, seed=42, attempt_index=0, rewrite_steps=2
    ).graph
    prepared, status = prepare_graph_geometry(graph, svg_width=1200, svg_height=750, font_size=14)
    assert status in {"unchanged", "crossings_added", "crossings_removed"}
    first = build_geometry(prepared, svg_width=1200, svg_height=750, font_size=14)
    second = build_geometry(prepared, svg_width=1200, svg_height=750, font_size=14)
    assert first.routes == second.routes
    assert [item.id for item in first.crossings] == prepared.metadata["crossing_ids"]
