"""Executable multi-constraint and unique-route reasoning operations."""

from __future__ import annotations

import random

import pytest

from pidfactory.domain.composition import (
    Equipment,
    Parallel,
    Serial,
    compile_process_network,
    composition_depth,
    directed_route_count,
    nested_diagnostic_tree,
)
from pidfactory.domain.grammar import compose_graph_detailed
from pidfactory.domain.graph import enumerate_process_paths
from pidfactory.domain.patterns import (
    build_bypass,
    build_serial_chain,
    build_shared_parallel,
    build_transfer,
)
from pidfactory.domain.rewrites import insert_inline_isolation_valve
from pidfactory.domain.schema import ComponentType, PatternId, QuestionFamily
from pidfactory.oracle import (
    AnswerType,
    answer_matches,
    generate_question,
    make_component_on_all_routes,
    make_required_avoiding,
    make_unique_route_sequence,
    make_unique_route_type_count,
    normalize_answer,
)
from pidfactory.oracle_registry import OracleArgumentError, evaluate_oracle
from pidfactory.validate import validate_graph


def _serial_graph():
    return build_serial_chain(700, random.Random(4), route_length_edges=4)


def test_unique_route_count_and_ordered_sequence_are_executable() -> None:
    graph = _serial_graph()
    count = make_unique_route_type_count(graph, random.Random(8))
    sequence = make_unique_route_sequence(graph, random.Random(9))
    assert count is not None and sequence is not None
    assert evaluate_oracle(graph, count.program, count.arguments).answer == count.answer
    assert evaluate_oracle(graph, sequence.program, sequence.arguments).answer == sequence.answer
    assert sequence.answer_type is AnswerType.TAG_SEQUENCE
    assert normalize_answer(sequence.answer, AnswerType.TAG_SEQUENCE) == sequence.answer
    assert answer_matches(sequence, normalize_answer(sequence.answer, AnswerType.TAG_SEQUENCE))
    assert not answer_matches(
        sequence,
        normalize_answer(
            " > ".join(reversed(str(sequence.answer).split(" > "))), AnswerType.TAG_SEQUENCE
        ),
    )


def test_required_and_avoided_constraints_support_positive_and_negative_cases() -> None:
    positive_graph = build_bypass(900, random.Random(0))
    positive = make_required_avoiding(positive_graph, random.Random(10), target_answer=True)
    assert positive is not None and positive.answer is True
    assert evaluate_oracle(positive_graph, positive.program, positive.arguments).answer is True

    negative_graph = _serial_graph()
    negative = make_required_avoiding(negative_graph, random.Random(10), target_answer=False)
    assert negative is not None and negative.answer is False
    assert evaluate_oracle(negative_graph, negative.program, negative.arguments).answer is False


def test_recursive_composition_constructs_two_nested_levels_and_three_routes() -> None:
    tree = nested_diagnostic_tree()
    assert composition_depth(tree) == 2
    assert directed_route_count(tree) == 3

    graph = compose_graph_detailed(
        PatternId.NESTED_NETWORK,
        seed=482,
        attempt_index=0,
        grammar_profile="diagnostic_v3",
        rewrite_steps=0,
    ).graph
    assert validate_graph(graph).ok
    source = next(item for item in graph.components if item.type is ComponentType.INLET)
    target = next(item for item in graph.components if item.type is ComponentType.OUTLET)
    assert len(enumerate_process_paths(graph, source.id, target.id)) == 3
    contract = graph.metadata["composition_contract"]
    assert contract["branch_nesting_depth"] == 2
    assert contract["directed_route_count"] == 3
    assert contract["component_count"] == len(graph.components)
    assert len(graph.junctions) == 4


def test_generic_composition_compiler_supports_three_alternatives() -> None:
    tree = Serial(
        (
            Equipment("common_feed", ComponentType.VESSEL),
            Parallel(
                (
                    Equipment("route_a", ComponentType.PUMP),
                    Serial(
                        (
                            Equipment("route_b_valve", ComponentType.VALVE),
                            Equipment("route_b_pump", ComponentType.PUMP),
                        )
                    ),
                    Equipment("route_c_exchanger", ComponentType.EXCHANGER),
                )
            ),
            Equipment("common_outlet_valve", ComponentType.VALVE),
        )
    )
    graph = compile_process_network(tree, 1800, production="three_alternative_test")
    source = next(item for item in graph.components if item.type is ComponentType.INLET)
    target = next(item for item in graph.components if item.type is ComponentType.OUTLET)
    assert composition_depth(tree) == 1
    assert directed_route_count(tree) == 3
    assert len(enumerate_process_paths(graph, source.id, target.id)) == 3
    assert validate_graph(graph).ok


def test_composition_compiler_rejects_oversized_trees_before_rendering() -> None:
    oversized = Serial(
        tuple(Equipment(f"pump_{index}", ComponentType.PUMP) for index in range(39))
    )
    with pytest.raises(ValueError, match="40-component bound"):
        compile_process_network(oversized, 1900, production="oversized_test")


def test_nested_composition_contract_supports_both_answers_after_tagging() -> None:
    graph = compose_graph_detailed(
        PatternId.NESTED_NETWORK,
        seed=482,
        attempt_index=0,
        grammar_profile="diagnostic_v3",
        rewrite_steps=0,
    ).graph
    role_ids = graph.metadata["composition_contract"]["role_ids"]
    assert all(component_id in graph.component_map() for component_id in role_ids.values())

    positive = make_required_avoiding(graph, random.Random(2), target_answer=True)
    negative = make_required_avoiding(graph, random.Random(2), target_answer=False)
    assert positive is not None and positive.answer is True
    assert negative is not None and negative.answer is False
    assert positive.arguments["required_id"] == role_ids["required_exchanger"]
    assert positive.arguments["avoid_id"] == role_ids["branch_exclusion"]
    assert negative.arguments["required_id"] == role_ids["required_exchanger"]
    assert negative.arguments["avoid_id"] == role_ids["shared_exclusion"]

    for spec in (positive, negative):
        result = evaluate_oracle(graph, spec.program, spec.arguments)
        assert result.answer is spec.answer
        routes = enumerate_process_paths(
            graph, spec.arguments["source_id"], spec.arguments["target_id"]
        )
        independently_checked = any(
            spec.arguments["required_id"] in nodes
            and spec.arguments["avoid_id"] not in nodes
            for nodes, _edges in routes
        )
        assert independently_checked is spec.answer


def test_every_route_question_checks_all_alternatives() -> None:
    chain = _serial_graph()
    positive = make_component_on_all_routes(chain, random.Random(3), target_answer=True)
    assert positive is not None and positive.answer is True
    assert evaluate_oracle(chain, positive.program, positive.arguments).answer is True

    bypass = build_bypass(900, random.Random(0))
    negative = make_component_on_all_routes(bypass, random.Random(3), target_answer=False)
    assert negative is not None and negative.answer is False
    assert evaluate_oracle(bypass, negative.program, negative.arguments).answer is False

    shared = build_shared_parallel(1500, random.Random(0))
    source = next(item for item in shared.components if item.type is ComponentType.INLET)
    target = next(item for item in shared.components if item.type is ComponentType.OUTLET)
    routes = enumerate_process_paths(shared, source.id, target.id)
    assert len(routes) == 2
    shared_components = set(routes[0][0]) & set(routes[1][0])
    assert any(
        item.id in shared_components and item.type is ComponentType.VESSEL
        for item in shared.components
    )
    positive = make_component_on_all_routes(shared, random.Random(11), target_answer=True)
    assert positive is not None and positive.answer is True
    assert evaluate_oracle(shared, positive.program, positive.arguments).answer is True


def test_unique_route_operations_reject_ambiguous_branching_graphs() -> None:
    graph = build_bypass(1200, random.Random(0))
    source = next(item for item in graph.components if item.type is ComponentType.INLET)
    target = next(item for item in graph.components if item.type is ComponentType.OUTLET)
    with pytest.raises(OracleArgumentError, match="exactly one directed route"):
        evaluate_oracle(
            graph,
            "ordered_equipment_on_unique_process_route",
            {"source_id": source.id, "target_id": target.id},
        )


def test_capability_routing_can_select_new_unique_sequence_operation() -> None:
    spec = generate_question(
        _serial_graph(),
        (QuestionFamily.PATH,),
        seed=21,
        sample_index=0,
        grammar_profile="diagnostic_v3",
        allowed_programs=("ordered_equipment_on_unique_process_route",),
    )
    assert spec is not None
    assert spec.program == "ordered_equipment_on_unique_process_route"


def test_rewrite_assumption_is_stored_as_one_statement_not_characters() -> None:
    graph = build_transfer(200, random.Random(0)).with_computed_occupancy()
    outcome = insert_inline_isolation_valve(
        graph,
        rng=random.Random(0),
        seed=0,
        attempt_index=0,
        rewrite_index=0,
    )
    assert outcome.graph is not None
    assert outcome.record.engineering_assumptions == (
        "Inline isolation valve inserted on a depicted pipe; no valve state implied.",
    )
    assert outcome.graph.assumptions[-1] == outcome.record.engineering_assumptions[-1]
