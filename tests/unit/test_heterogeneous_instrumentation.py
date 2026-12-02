from __future__ import annotations

import random

from pidfactory.domain.graph import enumerate_process_paths
from pidfactory.domain.patterns import build_competing_instrumentation
from pidfactory.domain.schema import ComponentType, QuestionFamily
from pidfactory.oracle import AnswerType, generate_question
from pidfactory.oracle_registry import evaluate_oracle
from pidfactory.validate import validate_graph, validate_oracle


def test_competing_instrumentation_builds_valid_typed_alternatives() -> None:
    graph = build_competing_instrumentation(900, random.Random(0))

    assert validate_graph(graph).ok
    assert len([c for c in graph.components if c.type is ComponentType.VESSEL]) == 2
    assert len([c for c in graph.components if c.type is ComponentType.PRESSURE_TRANSMITTER]) == 2
    assert len([c for c in graph.components if c.type is ComponentType.CONTROLLER]) == 2
    assert len([c for c in graph.components if c.type is ComponentType.CONTROL_VALVE]) == 2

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
    assert len(question.arguments["excluded_ids"]) == 1
    assert evaluate_oracle(graph, question.program, question.arguments).answer == question.answer
    assert validate_oracle(graph, question).ok
    assert len(question.edge_ids) >= 5


def test_branch_position_is_randomized_independently_of_tag_order() -> None:
    upper_vessels = []
    for seed in range(8):
        graph = build_competing_instrumentation(1500, random.Random(seed))
        hints = graph.metadata["layout_hints"]
        vessels = [c for c in graph.components if c.type is ComponentType.VESSEL]
        upper_vessels.append(min(vessels, key=lambda c: hints[c.id][1]).tag)

    assert len(set(upper_vessels)) > 1
