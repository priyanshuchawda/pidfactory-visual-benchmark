from __future__ import annotations

import random
from xml.etree import ElementTree as ET

from pidfactory.domain.graph import enumerate_process_paths
from pidfactory.domain.heterogeneous_interventions import (
    make_control_signal_position_family,
    make_control_valve_tag_reassignment_pair,
)
from pidfactory.domain.instrumentation_contract import (
    instrumentation_evidence_contract,
    instrumentation_strategy_predictions,
)
from pidfactory.domain.patterns import build_competing_instrumentation
from pidfactory.domain.schema import ComponentType, QuestionFamily
from pidfactory.oracle import AnswerType, generate_question
from pidfactory.oracle_registry import evaluate_oracle
from pidfactory.pipeline import render_graph
from pidfactory.validate import validate_graph, validate_oracle
from pidfactory.visual_reconstruction import audit_svg_typed_graph


def test_competing_instrumentation_builds_valid_typed_alternatives() -> None:
    graph = build_competing_instrumentation(900, random.Random(0))

    assert validate_graph(graph).ok
    branch_count = len([c for c in graph.components if c.type is ComponentType.VESSEL])
    assert branch_count in {2, 3}
    assert (
        len([c for c in graph.components if c.type is ComponentType.PRESSURE_TRANSMITTER])
        == branch_count
    )
    assert len([c for c in graph.components if c.type is ComponentType.CONTROLLER]) == branch_count
    assert len([c for c in graph.components if c.type is ComponentType.CONTROL_VALVE]) in {6, 8}

    source = next(c for c in graph.components if c.type is ComponentType.INLET)
    target = next(c for c in graph.components if c.type is ComponentType.OUTLET)
    assert len(enumerate_process_paths(graph, source.id, target.id)) == 2


def test_route_instrument_question_combines_constraints_and_typed_signal_trace() -> None:
    graph = build_competing_instrumentation(1200, random.Random(7))
    question = generate_question(
        graph,
        (QuestionFamily.INSTRUMENT,),
        seed=18,
        sample_index=0,
        grammar_profile="diagnostic_v3",
        allowed_programs=("route_instrument_control_valve",),
    )

    assert question is not None
    assert question.program == "route_instrument_control_valve"
    assert question.answer_type is AnswerType.TAG
    assert len(question.arguments["required_ids"]) == 1
    marker = graph.component_map()[question.arguments["required_ids"][0]]
    selected_vessel = graph.component_map()[question.arguments["vessel_id"]]
    assert marker.tag in question.prompt
    assert selected_vessel.tag not in question.prompt
    assert (
        len(question.arguments["excluded_ids"])
        == len(
            [component for component in graph.components if component.type is ComponentType.VESSEL]
        )
        - 1
    )
    assert evaluate_oracle(graph, question.program, question.arguments).answer == question.answer
    assert validate_oracle(graph, question).ok
    assert len(question.edge_ids) >= 5
    contract = instrumentation_evidence_contract(graph, question.arguments)
    assert contract["accepted"]
    assert contract["process_only_is_ambiguous"]
    assert contract["route_conditions_select_one_vessel"]
    assert contract["typed_instrument_chain_complete"]


def test_signal_assignment_family_changes_only_the_control_signal_endpoint() -> None:
    graph = build_competing_instrumentation(1230, random.Random(7))
    question = generate_question(
        graph,
        (QuestionFamily.INSTRUMENT,),
        seed=181,
        sample_index=0,
        grammar_profile="diagnostic_v3",
        allowed_programs=("route_instrument_control_valve",),
    )
    assert question is not None
    family = make_control_signal_position_family(graph, question)

    assert [state.position for state in family.states] == ["first", "middle", "last"]
    assert len({state.answer for state in family.states}) == 3
    assert all(state.question.prompt == question.prompt for state in family.states)
    assert all(
        [(component.id, component.tag, component.type) for component in state.graph.components]
        == [(component.id, component.tag, component.type) for component in graph.components]
        for state in family.states
    )
    assert all(state.graph.metadata == graph.metadata for state in family.states)
    for state in family.states:
        predictions = instrumentation_strategy_predictions(state.graph, state.question.arguments)
        contract = instrumentation_evidence_contract(state.graph, state.question.arguments)
        assert contract["accepted"]
        assert contract["typed_instrument_chain_complete"]
        assert isinstance(predictions["process_only"], tuple)
        if state.position == "first":
            assert predictions["first_valve_on_route"] == state.answer
        elif state.position == "middle":
            assert predictions["middle_valve_on_route"] == state.answer
        else:
            assert predictions["last_valve_on_route"] == state.answer
    process_edges = [edge for edge in graph.connections if edge.kind.value == "process_pipe"]
    measurements = [edge for edge in graph.connections if edge.kind.value == "measurement_link"]
    for state in family.states:
        assert [
            edge for edge in state.graph.connections if edge.kind.value == "process_pipe"
        ] == process_edges
        assert [
            edge for edge in state.graph.connections if edge.kind.value == "measurement_link"
        ] == measurements
        assert validate_graph(state.graph, spec=state.question).ok
        assert validate_oracle(state.graph, state.question).ok


def test_typed_svg_reconstruction_recovers_instrument_links_without_graph_metadata() -> None:
    graph = build_competing_instrumentation(1350, random.Random(3))
    artifacts = render_graph(
        graph,
        svg_width=2200,
        svg_height=1300,
        font_size=18,
        png_width=1600,
        png_height=950,
    )
    recovered, matches = audit_svg_typed_graph(graph, artifacts.svg_text)

    assert recovered.complete, recovered.issues
    assert matches
    branch_count = len(
        [component for component in graph.components if component.type is ComponentType.VESSEL]
    )
    assert sum(edge.kind == "measurement_link" for edge in recovered.edges) == branch_count
    assert sum(edge.kind == "control_signal" for edge in recovered.edges) == branch_count * 2


def test_typed_svg_audit_rejects_removed_control_signal() -> None:
    graph = build_competing_instrumentation(1450, random.Random(8))
    artifacts = render_graph(
        graph,
        svg_width=2700,
        svg_height=2100,
        font_size=18,
        png_width=1800,
        png_height=1400,
    )
    root = ET.fromstring(artifacts.svg_text)
    signal = next(
        element
        for element in root
        if element.tag.rsplit("}", 1)[-1] == "polyline"
        and element.attrib.get("stroke") == "#2563eb"
    )
    root.remove(signal)
    recovered, matches = audit_svg_typed_graph(graph, ET.tostring(root, encoding="unicode"))

    assert recovered.complete
    assert not matches


def test_branch_position_is_randomized_independently_of_tag_order() -> None:
    upper_vessels = []
    for seed in range(8):
        graph = build_competing_instrumentation(1500, random.Random(seed))
        hints = graph.metadata["layout_hints"]
        vessels = [c for c in graph.components if c.type is ComponentType.VESSEL]
        upper_vessels.append(min(vessels, key=lambda c: hints[c.id][1]).tag)

    assert len(set(upper_vessels)) > 1


def test_control_valve_tag_swap_is_pivotal_and_preserves_question_and_topology() -> None:
    graph = build_competing_instrumentation(1800, random.Random(13))
    question = generate_question(
        graph,
        (QuestionFamily.INSTRUMENT,),
        seed=21,
        sample_index=0,
        grammar_profile="diagnostic_v3",
        allowed_programs=("route_instrument_control_valve",),
    )
    assert question is not None

    family = make_control_valve_tag_reassignment_pair(graph, question)

    assert family.first.question.prompt == family.second.question.prompt
    assert family.first.question.arguments == family.second.question.arguments
    assert family.first.answer != family.second.answer
    assert family.first.graph.connections == family.second.graph.connections
    assert family.first.graph.junctions == family.second.graph.junctions
    assert family.first.graph.metadata == family.second.graph.metadata
    assert validate_graph(family.second.graph, spec=family.second.question).ok
    assert validate_oracle(family.first.graph, family.first.question).ok
    assert validate_oracle(family.second.graph, family.second.question).ok
