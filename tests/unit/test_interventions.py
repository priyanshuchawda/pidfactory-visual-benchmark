"""Graph-certified truth-table intervention-family tests."""

from __future__ import annotations

from pidfactory.domain.interventions import make_reachability_intervention_family
from pidfactory.oracle_registry import evaluate_oracle
from pidfactory.validate import validate_graph


def test_reachability_intervention_family_is_complete_and_graph_valid() -> None:
    family = make_reachability_intervention_family(23)

    assert family.expression == "A AND (B OR C)"
    assert family.variable_edge_ids == ("L002", "L004", "L008")
    assert family.answer_vector() == (False, False, False, False, False, True, True, True)
    dependency = family.dependency_certificate()
    assert dependency["pivotal_contexts"] == {
        "A": [{"B": False, "C": True}, {"B": True, "C": False}, {"B": True, "C": True}],
        "B": [{"A": True, "C": False}],
        "C": [{"A": True, "B": False}],
    }
    assert dependency["minimal_changes_from_all_false_to_true"] == [["A", "B"], ["A", "C"]]
    assert dependency["minimal_changes_from_all_true_to_false"] == [["A"], ["B", "C"]]
    assert len({variant.graph_hash for variant in family.variants}) == 8
    assert len({variant.question.prompt for variant in family.variants}) == 1

    baseline = family.variants[-1].graph
    for variant in family.variants:
        assert validate_graph(variant.graph).ok
        assert evaluate_oracle(
            variant.graph, variant.question.program, variant.question.arguments
        ).answer is variant.expected_answer
        assert tuple(component.id for component in variant.graph.components) == tuple(
            component.id for component in baseline.components
        )
        assert tuple(junction.id for junction in variant.graph.junctions) == tuple(
            junction.id for junction in baseline.junctions
        )
        assert tuple(edge.id for edge in variant.graph.connections) == tuple(
            edge.id for edge in baseline.connections
        )
        for enabled, edge_id in zip(variant.state, family.variable_edge_ids, strict=True):
            base_edge = baseline.connection_map()[edge_id]
            variant_edge = variant.graph.connection_map()[edge_id]
            expected_source = base_edge.source if enabled else base_edge.target
            expected_target = base_edge.target if enabled else base_edge.source
            assert variant_edge.source == expected_source
            assert variant_edge.target == expected_target


def test_reachability_intervention_family_replays_from_seed() -> None:
    first = make_reachability_intervention_family(81)
    replay = make_reachability_intervention_family(81)
    different = make_reachability_intervention_family(82)
    assert [item.graph_hash for item in first.variants] == [
        item.graph_hash for item in replay.variants
    ]
    assert first.answer_vector() == replay.answer_vector() == different.answer_vector()
    assert first.variants[0].graph_hash != different.variants[0].graph_hash
