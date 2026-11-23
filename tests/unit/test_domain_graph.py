"""Unit tests for the typed semantic graph and process-only queries."""

from __future__ import annotations

from pidfactory.domain.grammar import compose_graph
from pidfactory.domain.graph import (
    count_components,
    direct_connection,
    enumerate_process_paths,
    process_projection,
    reachable,
    reachable_by_enumeration,
    semantic_graph_hash,
)
from pidfactory.domain.schema import (
    Component,
    ComponentType,
    Connection,
    DiagramGraph,
    EdgeKind,
    Endpoint,
    PatternId,
    Port,
    PortMedium,
    PortRole,
)
from pidfactory.validate import validate_graph


def _signal_only_graph() -> DiagramGraph:
    inlet = Component(
        id="IN",
        type=ComponentType.INLET,
        tag="IN-1",
        ports=(
            Port(
                id="IN.p", component_id="IN", role=PortRole.PROCESS_OUT, medium=PortMedium.PROCESS
            ),
            Port(id="IN.s", component_id="IN", role=PortRole.SIGNAL_OUT, medium=PortMedium.SIGNAL),
        ),
    )
    outlet = Component(
        id="OUT",
        type=ComponentType.OUTLET,
        tag="OUT-1",
        ports=(
            Port(
                id="OUT.p", component_id="OUT", role=PortRole.PROCESS_IN, medium=PortMedium.PROCESS
            ),
            Port(id="OUT.s", component_id="OUT", role=PortRole.SIGNAL_IN, medium=PortMedium.SIGNAL),
        ),
    )
    signal = Connection(
        id="S1",
        kind=EdgeKind.CONTROL_SIGNAL,
        source=Endpoint(kind="port", id="IN.s"),
        target=Endpoint(kind="port", id="OUT.s"),
    )
    return DiagramGraph(
        id="signal-only",
        pattern_id=PatternId.TRANSFER,
        components=(inlet, outlet),
        junctions=(),
        connections=(signal,),
        assumptions=("Test fixture only; no process connection exists.",),
        profile="unit-test",
        legend_version="pidfactory-legend-1.0",
    )


def test_all_patterns_have_internally_consistent_semantic_graphs() -> None:
    for pattern in PatternId:
        graph = compose_graph(pattern, seed=13, attempt_index=1)
        report = validate_graph(graph)
        assert report.ok, (pattern.value, report.failed_codes())


def test_bfs_and_path_enumeration_agree_for_all_component_pairs() -> None:
    for pattern in PatternId:
        graph = compose_graph(pattern, seed=42, attempt_index=0)
        ids = [component.id for component in graph.components]
        for source in ids:
            for target in ids:
                assert reachable(graph, source, target) == reachable_by_enumeration(
                    graph, source, target
                ), (pattern.value, source, target)


def test_signal_edges_never_create_process_reachability() -> None:
    graph = _signal_only_graph()
    projection = process_projection(graph)
    assert projection.number_of_edges() == 0
    assert not reachable(graph, "IN", "OUT")
    assert not reachable_by_enumeration(graph, "IN", "OUT")
    assert enumerate_process_paths(graph, "IN", "OUT") == []


def test_direct_connection_is_not_confused_with_indirect_route() -> None:
    graph = compose_graph(PatternId.TRANSFER, seed=42, attempt_index=0)
    direct_edges = [
        connection
        for connection in graph.connections
        if connection.kind is EdgeKind.PROCESS_PIPE
        and graph.endpoint_owner_id(connection.source) in graph.component_map()
        and graph.endpoint_owner_id(connection.target) in graph.component_map()
    ]
    assert direct_edges
    edge = direct_edges[0]
    source = graph.endpoint_owner_id(edge.source)
    target = graph.endpoint_owner_id(edge.target)
    assert edge.id in direct_connection(graph, source, target)
    assert count_components(graph, ComponentType.VESSEL) == 1


def test_semantic_hash_ignores_component_tuple_order() -> None:
    graph = compose_graph(PatternId.BYPASS, seed=7, attempt_index=0)
    shuffled = graph.model_copy(update={"components": tuple(reversed(graph.components))})
    assert semantic_graph_hash(graph) == semantic_graph_hash(shuffled)
