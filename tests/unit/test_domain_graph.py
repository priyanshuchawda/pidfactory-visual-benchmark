"""Unit tests for the typed semantic graph and process-only queries."""

from __future__ import annotations

import random
from pathlib import Path

import pytest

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
    from pidfactory.domain.patterns import BUILDERS

    for pattern in BUILDERS:
        graph = BUILDERS[pattern](13, random.Random(1))
        report = validate_graph(graph)
        assert report.ok, (pattern.value, report.failed_codes())


def test_grammar_profiles_keep_legacy_default_and_opt_in_expansion() -> None:
    from pidfactory.config import GeneratorConfig, load_config
    from pidfactory.domain.patterns import EXPANDED_PATTERNS, LEGACY_PATTERNS
    from pidfactory.domain.rewrites import EXPANDED_OPERATORS, LEGACY_OPERATORS

    legacy = GeneratorConfig()
    expanded = load_config(None, grammar_profile="expanded_v2")
    example = load_config(Path("examples/expanded_v2.yaml"))
    explicit = load_config(None, grammar_profile="expanded_v2", patterns=["transfer"])
    direct_explicit = GeneratorConfig(grammar_profile="expanded_v2", patterns=(PatternId.TRANSFER,))
    assert legacy.patterns == LEGACY_PATTERNS
    assert legacy.rewrite_operators == LEGACY_OPERATORS
    assert expanded.patterns == EXPANDED_PATTERNS
    assert expanded.rewrite_operators == EXPANDED_OPERATORS
    assert example.grammar_profile == "expanded_v2"
    assert example.patterns == EXPANDED_PATTERNS
    assert explicit.patterns == (PatternId.TRANSFER,)
    assert explicit.rewrite_operators == EXPANDED_OPERATORS
    assert direct_explicit.patterns == (PatternId.TRANSFER,)
    try:
        compose_graph(PatternId.MULTI_STAGE, seed=42, attempt_index=0)
    except ValueError as exc:
        assert "expanded_v2" in str(exc)
    else:
        raise AssertionError("expanded pattern must require explicit profile opt-in")
    expanded_graph = compose_graph(
        PatternId.MULTI_STAGE,
        seed=42,
        attempt_index=0,
        grammar_profile="expanded_v2",
    )
    assert expanded_graph.metadata["grammar_profile"] == "expanded_v2"


def test_diagnostic_profile_defaults_to_diagnostic_patterns_and_priority_capabilities() -> None:
    from pidfactory.capabilities import PRIORITY_CAPABILITIES
    from pidfactory.config import GeneratorConfig, load_config
    from pidfactory.domain.patterns import DIAGNOSTIC_PATTERNS
    from pidfactory.domain.rewrites import EXPANDED_OPERATORS

    config = GeneratorConfig(grammar_profile="diagnostic_v3")
    no_targets = GeneratorConfig(grammar_profile="diagnostic_v3", target_capabilities=())
    example = load_config(Path("examples/diagnostic_v3.yaml"))
    assert config.patterns == DIAGNOSTIC_PATTERNS
    assert config.rewrite_operators == EXPANDED_OPERATORS
    assert config.target_capabilities == PRIORITY_CAPABILITIES
    assert no_targets.target_capabilities == ()
    assert example.grammar_profile == "diagnostic_v3"
    assert example.balance_families is False


def test_diagnostic_capability_and_family_quotas_are_not_silently_combined() -> None:
    from pidfactory.config import GeneratorConfig

    with pytest.raises(ValueError, match="separate sampling controls"):
        GeneratorConfig(
            grammar_profile="diagnostic_v3",
            target_capabilities=("multi_hop_connectivity",),
            balance_families=True,
        )


def test_bfs_and_path_enumeration_agree_for_all_component_pairs() -> None:
    from pidfactory.domain.patterns import EXPANDED_PATTERNS, LEGACY_PATTERNS

    for pattern in EXPANDED_PATTERNS:
        graph = compose_graph(
            pattern,
            seed=42,
            attempt_index=0,
            grammar_profile="expanded_v2" if pattern not in LEGACY_PATTERNS else "legacy_v1",
        )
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
