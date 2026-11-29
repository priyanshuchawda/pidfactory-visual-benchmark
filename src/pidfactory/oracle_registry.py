"""Fail-closed registry of executable reference-answer programs.

Every question family has exactly one typed oracle implementation. Validation
recomputes the answer from the saved graph; an unknown program or malformed
argument is an error, never a silent pass. These functions are independent of
question phrasing and never use a language model or OCR.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from pidfactory.domain.graph import (
    direct_connection,
    enumerate_process_paths,
    find_process_path,
    outgoing_process_degree,
    process_predecessors,
    reachable,
    reachable_by_enumeration,
)
from pidfactory.domain.schema import (
    ComponentType,
    DiagramGraph,
    EdgeKind,
    QuestionFamily,
)
from pidfactory.oracle import AnswerType, ScalarAnswer


class UnknownOracleProgram(ValueError):
    """Raised when a task names a program that is not in the registry."""


class OracleArgumentError(ValueError):
    """Raised when oracle arguments are missing, mistyped or ambiguous."""


@dataclass(frozen=True)
class OracleResult:
    """The independently recomputed answer and its visible evidence IDs."""

    answer: ScalarAnswer
    answer_type: AnswerType
    component_ids: tuple[str, ...]
    edge_ids: tuple[str, ...]
    detail: str = ""


@dataclass(frozen=True)
class OracleImpl:
    """Typed registry entry for one program."""

    family: QuestionFamily
    answer_type: AnswerType
    compute: Callable[[DiagramGraph, dict[str, Any]], OracleResult]


def _str_arg(arguments: dict[str, Any], name: str) -> str:
    value = arguments.get(name)
    if not isinstance(value, str) or not value:
        raise OracleArgumentError(f"{name} must be a non-empty string; got {value!r}")
    return value


def _resolve_node(graph: DiagramGraph, node_id: str) -> str:
    if node_id not in graph.component_map() and node_id not in graph.junction_map():
        raise OracleArgumentError(f"unknown referenced node: {node_id}")
    return node_id


def _resolve_component(graph: DiagramGraph, node_id: str, expected: ComponentType) -> str:
    _resolve_node(graph, node_id)
    component = graph.component_map().get(node_id)
    if component is None or component.type is not expected:
        raise OracleArgumentError(f"{node_id} is not a {expected.value}")
    return node_id


def _count_components(graph: DiagramGraph, arguments: dict[str, Any]) -> OracleResult:
    raw = _str_arg(arguments, "component_type")
    try:
        component_type = ComponentType(raw)
    except ValueError as exc:
        raise OracleArgumentError(f"unknown component_type: {raw}") from exc
    ids = tuple(
        sorted(component.id for component in graph.components if component.type is component_type)
    )
    return OracleResult(len(ids), AnswerType.INTEGER, ids, (), f"counted {component_type.value}")


def _tag_of_process_predecessor(graph: DiagramGraph, arguments: dict[str, Any]) -> OracleResult:
    pump_id = _resolve_component(graph, _str_arg(arguments, "pump_id"), ComponentType.PUMP)
    predecessors = sorted(
        node_id
        for node_id in process_predecessors(graph, pump_id)
        if node_id in graph.component_map()
    )
    if not predecessors:
        raise OracleArgumentError(f"no process predecessor for {pump_id}")
    source = graph.component_map()[predecessors[0]]
    return OracleResult(source.tag, AnswerType.TAG, (pump_id, source.id), ())


def _direct_process_connection(graph: DiagramGraph, arguments: dict[str, Any]) -> OracleResult:
    node_a = _resolve_node(graph, _str_arg(arguments, "node_a"))
    node_b = _resolve_node(graph, _str_arg(arguments, "node_b"))
    edge_ids = tuple(direct_connection(graph, node_a, node_b))
    return OracleResult(bool(edge_ids), AnswerType.BOOLEAN, (node_a, node_b), edge_ids)


def _reachability(graph: DiagramGraph, arguments: dict[str, Any], *, avoid: bool) -> OracleResult:
    source = _resolve_node(graph, _str_arg(arguments, "source_id"))
    target = _resolve_node(graph, _str_arg(arguments, "target_id"))
    avoid_ids: tuple[str, ...] = ()
    if avoid and arguments.get("avoid_id") is not None:
        avoid_ids = (_resolve_node(graph, _str_arg(arguments, "avoid_id")),)
    primary = reachable(graph, source, target, avoid=avoid_ids)
    independent = reachable_by_enumeration(graph, source, target, avoid=avoid_ids)
    if primary != independent:
        raise OracleArgumentError("independent reachability algorithms disagree")
    return OracleResult(
        primary,
        AnswerType.BOOLEAN,
        (source, target, *avoid_ids),
        (),
        "bfs and bounded path enumeration agree",
    )


def _reachable_process(graph: DiagramGraph, arguments: dict[str, Any]) -> OracleResult:
    return _reachability(graph, arguments, avoid=False)


def _shortest_process_route_length(graph: DiagramGraph, arguments: dict[str, Any]) -> OracleResult:
    source = _resolve_node(graph, _str_arg(arguments, "source_id"))
    target = _resolve_node(graph, _str_arg(arguments, "target_id"))
    path = find_process_path(graph, source, target)
    if path is None:
        raise OracleArgumentError("no depicted directed process route exists")
    node_ids, edge_ids = path
    # Independent check using a separately constructed, breadth-first edge
    # frontier. The reference is edge count, not operating flow.
    adjacency: dict[str, list[tuple[str, str]]] = {}
    for connection in graph.connections:
        if connection.kind is EdgeKind.PROCESS_PIPE:
            a = graph.endpoint_owner_id(connection.source)
            b = graph.endpoint_owner_id(connection.target)
            adjacency.setdefault(a, []).append((b, connection.id))
    frontier = [(source, 0)]
    distances = {source: 0}
    while frontier:
        current, distance = frontier.pop(0)
        for neighbor, _ in adjacency.get(current, []):
            if neighbor not in distances:
                distances[neighbor] = distance + 1
                frontier.append((neighbor, distance + 1))
    if distances.get(target) != len(edge_ids):
        raise OracleArgumentError("independent shortest-route algorithms disagree")
    return OracleResult(len(edge_ids), AnswerType.INTEGER, tuple(node_ids), tuple(edge_ids))


def _exists_path_avoiding(graph: DiagramGraph, arguments: dict[str, Any]) -> OracleResult:
    return _reachability(graph, arguments, avoid=True)


def _outgoing_process_degree(graph: DiagramGraph, arguments: dict[str, Any]) -> OracleResult:
    junction_id = _str_arg(arguments, "junction_id")
    if junction_id not in graph.junction_map():
        raise OracleArgumentError(f"unknown junction: {junction_id}")
    return OracleResult(
        outgoing_process_degree(graph, junction_id), AnswerType.INTEGER, (junction_id,), ()
    )


def _compare_branch_route_lengths(graph: DiagramGraph, arguments: dict[str, Any]) -> OracleResult:
    split_id = _resolve_node(graph, _str_arg(arguments, "split_id"))
    merge_id = _resolve_node(graph, _str_arg(arguments, "merge_id"))
    branch_a = _resolve_node(graph, _str_arg(arguments, "branch_a_id"))
    branch_b = _resolve_node(graph, _str_arg(arguments, "branch_b_id"))
    if split_id not in graph.junction_map() or merge_id not in graph.junction_map():
        raise OracleArgumentError("split_id and merge_id must name explicit junctions")
    if branch_a not in graph.component_map() or branch_b not in graph.component_map():
        raise OracleArgumentError("branch markers must name components")
    if branch_a == branch_b:
        raise OracleArgumentError("branch markers must identify different components")
    routes = enumerate_process_paths(graph, split_id, merge_id, max_paths=65)
    if len(routes) != 2:
        raise OracleArgumentError("branch comparison requires exactly two unambiguous routes")
    route_a = [route for route in routes if branch_a in route[0]]
    route_b = [route for route in routes if branch_b in route[0]]
    if len(route_a) != 1 or len(route_b) != 1 or route_a[0] == route_b[0]:
        raise OracleArgumentError("branch marker does not identify one distinct route")
    result = len(route_a[0][1]) > len(route_b[0][1])
    nodes = tuple(sorted(set(route_a[0][0]) | set(route_b[0][0])))
    edges = tuple(sorted(set(route_a[0][1]) | set(route_b[0][1])))
    return OracleResult(result, AnswerType.BOOLEAN, nodes, edges)


def _measurement_target(graph: DiagramGraph, arguments: dict[str, Any]) -> OracleResult:
    vessel_id = _resolve_component(graph, _str_arg(arguments, "vessel_id"), ComponentType.VESSEL)
    links = [
        connection
        for connection in graph.connections
        if connection.kind is EdgeKind.MEASUREMENT_LINK
        and graph.endpoint_owner_id(connection.source) == vessel_id
    ]
    transmitter_ids = {graph.endpoint_owner_id(connection.target) for connection in links}
    if len(transmitter_ids) != 1:
        raise OracleArgumentError(
            f"measurement target for {vessel_id} is ambiguous: {sorted(transmitter_ids)}"
        )
    transmitter_id = next(iter(transmitter_ids))
    transmitter = graph.component_map().get(transmitter_id)
    if transmitter is None or transmitter.type is not ComponentType.PRESSURE_TRANSMITTER:
        raise OracleArgumentError(f"{transmitter_id} is not a pressure transmitter")
    return OracleResult(
        transmitter.tag,
        AnswerType.TAG,
        (vessel_id, transmitter_id),
        tuple(sorted(connection.id for connection in links)),
    )


def _control_signal_source(graph: DiagramGraph, arguments: dict[str, Any]) -> OracleResult:
    valve_id = _resolve_component(
        graph, _str_arg(arguments, "valve_id"), ComponentType.CONTROL_VALVE
    )
    signals = [
        connection
        for connection in graph.connections
        if connection.kind is EdgeKind.CONTROL_SIGNAL
        and graph.endpoint_owner_id(connection.target) == valve_id
    ]
    controller_ids = {graph.endpoint_owner_id(connection.source) for connection in signals}
    if len(controller_ids) != 1:
        raise OracleArgumentError(
            f"control source for {valve_id} is ambiguous: {sorted(controller_ids)}"
        )
    controller_id = next(iter(controller_ids))
    controller = graph.component_map().get(controller_id)
    if controller is None or controller.type is not ComponentType.CONTROLLER:
        raise OracleArgumentError(f"{controller_id} is not a controller")
    return OracleResult(
        controller.tag,
        AnswerType.TAG,
        (controller_id, valve_id),
        tuple(sorted(connection.id for connection in signals)),
    )


def _marker_has_junction(graph: DiagramGraph, arguments: dict[str, Any]) -> OracleResult:
    marker_id = _str_arg(arguments, "marker_id")
    if marker_id in graph.junction_map():
        return OracleResult(True, AnswerType.BOOLEAN, (marker_id,), ())
    declared = graph.metadata.get("crossing_ids", [])
    if isinstance(declared, list) and marker_id in declared:
        return OracleResult(False, AnswerType.BOOLEAN, (marker_id,), ())
    raise OracleArgumentError(f"unknown marker: {marker_id}")


ORACLE_PROGRAMS: dict[str, OracleImpl] = {
    "count_components": OracleImpl(QuestionFamily.COUNT, AnswerType.INTEGER, _count_components),
    "tag_of_process_predecessor": OracleImpl(
        QuestionFamily.TAG, AnswerType.TAG, _tag_of_process_predecessor
    ),
    "direct_process_connection": OracleImpl(
        QuestionFamily.DIRECT, AnswerType.BOOLEAN, _direct_process_connection
    ),
    "reachable_process": OracleImpl(QuestionFamily.PATH, AnswerType.BOOLEAN, _reachable_process),
    "shortest_process_route_length": OracleImpl(
        QuestionFamily.PATH, AnswerType.INTEGER, _shortest_process_route_length
    ),
    "exists_path_avoiding": OracleImpl(
        QuestionFamily.BYPASS, AnswerType.BOOLEAN, _exists_path_avoiding
    ),
    "outgoing_process_degree": OracleImpl(
        QuestionFamily.BRANCH, AnswerType.INTEGER, _outgoing_process_degree
    ),
    "compare_branch_route_lengths": OracleImpl(
        QuestionFamily.BRANCH, AnswerType.BOOLEAN, _compare_branch_route_lengths
    ),
    "measurement_target": OracleImpl(
        QuestionFamily.INSTRUMENT, AnswerType.TAG, _measurement_target
    ),
    "control_signal_source": OracleImpl(
        QuestionFamily.CONTROL, AnswerType.TAG, _control_signal_source
    ),
    "marker_has_junction": OracleImpl(
        QuestionFamily.CROSSING, AnswerType.BOOLEAN, _marker_has_junction
    ),
}


def evaluate_oracle(graph: DiagramGraph, program: str, arguments: dict[str, Any]) -> OracleResult:
    """Recompute a reference answer, failing closed on unknown programs."""
    implementation = ORACLE_PROGRAMS.get(program)
    if implementation is None:
        raise UnknownOracleProgram(f"unsupported oracle program: {program!r}")
    if not isinstance(arguments, dict):
        raise OracleArgumentError("oracle arguments must be a mapping")
    result = implementation.compute(graph, dict(arguments))
    if result.answer_type is not implementation.answer_type:
        raise OracleArgumentError(f"{program} returned the wrong answer type")
    return result


def oracle_family(program: str) -> QuestionFamily | None:
    """Return the declared family for a program, or None if unsupported."""
    implementation = ORACLE_PROGRAMS.get(program)
    return implementation.family if implementation else None


__all__ = [
    "ORACLE_PROGRAMS",
    "OracleArgumentError",
    "OracleImpl",
    "OracleResult",
    "UnknownOracleProgram",
    "evaluate_oracle",
    "oracle_family",
]
