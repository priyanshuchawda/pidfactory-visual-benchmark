"""Executable audits for whether a question needs its typed evidence."""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from pidfactory.domain.graph import enumerate_process_paths
from pidfactory.domain.schema import ComponentType, DiagramGraph, EdgeKind
from pidfactory.oracle_registry import evaluate_oracle


def _as_ids(value: object) -> set[str]:
    return {str(item) for item in value} if isinstance(value, list | tuple) else set()


def _eligible_routes(
    graph: DiagramGraph, arguments: Mapping[str, Any], *, ignore_constraints: bool = False
):
    source, target = str(arguments["source_id"]), str(arguments["target_id"])
    required = set() if ignore_constraints else _as_ids(arguments.get("required_ids", []))
    excluded = set() if ignore_constraints else _as_ids(arguments.get("excluded_ids", []))
    return tuple(
        (nodes, edges)
        for nodes, edges in enumerate_process_paths(graph, source, target)
        if required.issubset(nodes) and not excluded.intersection(nodes)
    )


def _valves_on_routes(graph: DiagramGraph, routes) -> set[str]:
    valve_ids = {
        component.id
        for component in graph.components
        if component.type is ComponentType.CONTROL_VALVE
    }
    return {node for nodes, _ in routes for node in nodes if node in valve_ids}


def _ordered_valves_on_routes(graph: DiagramGraph, routes) -> tuple[tuple[str, ...], ...]:
    valve_ids = {
        component.id
        for component in graph.components
        if component.type is ComponentType.CONTROL_VALVE
    }
    components = graph.component_map()
    return tuple(
        tuple(components[node].tag for node in nodes if node in valve_ids) for nodes, _ in routes
    )


def instrumentation_strategy_predictions(
    graph: DiagramGraph, arguments: Mapping[str, Any]
) -> dict[str, object]:
    """Return deterministic competing answers from deliberately limited solvers.

    These are behavioral baselines, not claims about a model's internal process.
    Set-valued outputs represent ambiguity rather than a forced guess.
    """
    correct = evaluate_oracle(graph, "route_instrument_control_valve", dict(arguments)).answer
    routes = _eligible_routes(graph, arguments)
    valve_ids = _valves_on_routes(graph, routes)
    components = graph.component_map()
    candidates = {components[item].tag for item in valve_ids}
    process_only: object = (
        next(iter(candidates)) if len(candidates) == 1 else tuple(sorted(candidates))
    )
    ordered_route_valves = _ordered_valves_on_routes(graph, routes)
    ordered = next((items for items in ordered_route_valves if items), ())
    first_valve = ordered[0] if ordered else None
    last_valve = ordered[-1] if ordered else None
    middle_valve = ordered[(len(ordered) - 1) // 2] if ordered else None

    vessel_id = str(arguments["vessel_id"])
    hints = graph.metadata.get("layout_hints", {})
    vessel_point = hints.get(vessel_id) if isinstance(hints, dict) else None
    nearest: str | None = None
    if isinstance(vessel_point, list | tuple) and len(vessel_point) == 2:
        ranked = []
        for component_id in valve_ids:
            point = hints.get(component_id) if isinstance(hints, dict) else None
            if isinstance(point, list | tuple) and len(point) == 2:
                distance = (float(point[0]) - float(vessel_point[0])) ** 2 + (
                    float(point[1]) - float(vessel_point[1])
                ) ** 2
                ranked.append((distance, components[component_id].tag))
        if ranked:
            nearest = min(ranked)[1]

    suffix_match = re.search(r"-(\d+)$", components[vessel_id].tag)
    arithmetic: str | None = None
    if suffix_match:
        wanted = int(suffix_match.group(1)) + 1
        arithmetic = next(
            (
                item.tag
                for item in graph.components
                if item.type is ComponentType.CONTROL_VALVE
                and (match := re.search(r"-(\d+)$", item.tag))
                and int(match.group(1)) == wanted
            ),
            None,
        )

    unconstrained = _valves_on_routes(
        graph, _eligible_routes(graph, arguments, ignore_constraints=True)
    )
    unconstrained_tags = tuple(sorted(components[item].tag for item in unconstrained))
    return {
        "correct_typed_solver": correct,
        "process_only": process_only,
        "same_route_valve_set": tuple(sorted(candidates)),
        "first_valve_on_route": first_valve,
        "last_valve_on_route": last_valve,
        "middle_valve_on_route": middle_valve,
        "nearest_control_valve": nearest,
        "ignored_route_constraints": tuple(sorted(components[item].tag for item in unconstrained)),
        "vessel_suffix_plus_one": arithmetic,
        "typed_edges_used": sorted(
            edge.kind.value
            for edge in graph.connections
            if edge.kind in {EdgeKind.MEASUREMENT_LINK, EdgeKind.CONTROL_SIGNAL}
            and graph.endpoint_owner_id(edge.source) in {vessel_id}
        ),
        "unconstrained_candidate_count": len(unconstrained_tags),
    }


def instrumentation_evidence_contract(
    graph: DiagramGraph, arguments: Mapping[str, Any]
) -> dict[str, object]:
    """Certify process ambiguity and disagreement with visual-nearest/tag shortcuts."""
    predictions = instrumentation_strategy_predictions(graph, arguments)
    answer = str(predictions["correct_typed_solver"])
    candidate_set = predictions["same_route_valve_set"]
    return {
        "accepted": (
            isinstance(candidate_set, tuple)
            and len(candidate_set) > 1
            and predictions["nearest_control_valve"] != answer
            and predictions["first_valve_on_route"] != answer
            and predictions["last_valve_on_route"] != answer
            and predictions["middle_valve_on_route"] == answer
            and predictions["vessel_suffix_plus_one"] != answer
        ),
        "correct_answer": answer,
        "process_only_is_ambiguous": isinstance(candidate_set, tuple) and len(candidate_set) > 1,
        "nearest_disagrees": predictions["nearest_control_valve"] != answer,
        "first_valve_disagrees": predictions["first_valve_on_route"] != answer,
        "last_valve_disagrees": predictions["last_valve_on_route"] != answer,
        "middle_valve_agrees": predictions["middle_valve_on_route"] == answer,
        "tag_arithmetic_disagrees": predictions["vessel_suffix_plus_one"] != answer,
        "predictions": predictions,
    }
