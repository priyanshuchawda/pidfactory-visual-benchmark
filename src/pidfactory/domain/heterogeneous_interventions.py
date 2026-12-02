"""Controlled interventions for mixed process and instrument diagrams."""

from __future__ import annotations

from dataclasses import dataclass

from pidfactory.domain.graph import semantic_graph_hash
from pidfactory.domain.schema import ComponentType, DiagramGraph
from pidfactory.oracle import AnswerType, QuestionSpec
from pidfactory.oracle_registry import evaluate_oracle


@dataclass(frozen=True)
class TagReassignmentState:
    """One valid state of a control-valve tag reassignment intervention."""

    swapped: bool
    graph: DiagramGraph
    question: QuestionSpec
    answer: str
    graph_hash: str


@dataclass(frozen=True)
class TagReassignmentPair:
    """Matched answer-changing states with an identical question and topology."""

    first: TagReassignmentState
    second: TagReassignmentState
    reassigned_component_ids: tuple[str, str]


def make_control_valve_tag_reassignment_pair(
    graph: DiagramGraph, question: QuestionSpec
) -> TagReassignmentPair:
    """Swap two visible control-valve tags while preserving the question text.

    This intervention changes only label-to-symbol assignments. The semantic
    process/instrument relationships, coordinates and question program remain
    fixed. It is suited to a model-facing question whose response identifies a
    control valve by its visible tag.
    """
    if question.program != "route_instrument_control_valve":
        raise ValueError("tag reassignment requires the route_instrument_control_valve question")
    if question.answer_type is not AnswerType.TAG:
        raise ValueError("tag reassignment requires a tag-valued answer")
    valves = sorted(
        (item for item in graph.components if item.type is ComponentType.CONTROL_VALVE),
        key=lambda item: item.id,
    )
    if len(valves) != 2:
        raise ValueError("tag reassignment currently requires exactly two control valves")
    if valves[0].tag == valves[1].tag:
        raise ValueError("control-valve tags must be distinct")

    swapped_tags = {valves[0].id: valves[1].tag, valves[1].id: valves[0].tag}
    swapped_components = tuple(
        component.model_copy(update={"tag": swapped_tags[component.id]})
        if component.id in swapped_tags
        else component
        for component in graph.components
    )
    swapped_graph = graph.model_copy(update={"components": swapped_components})
    result = evaluate_oracle(swapped_graph, question.program, question.arguments)
    if not isinstance(result.answer, str):
        raise ValueError("tag reassignment oracle returned a non-string answer")
    if result.answer == question.answer:
        raise ValueError("tag swap did not change the answer; refusing a non-pivotal family")

    swapped_question = question.model_copy(
        update={
            "answer": result.answer,
            "accepted_answers": (result.answer,),
            "solution": "Follow the same visible process and instrument relationships, then read the reassigned control-valve tag.",
            "component_ids": result.component_ids,
            "edge_ids": result.edge_ids,
        }
    )
    first = TagReassignmentState(
        False, graph, question, str(question.answer), semantic_graph_hash(graph)
    )
    second = TagReassignmentState(
        True, swapped_graph, swapped_question, result.answer, semantic_graph_hash(swapped_graph)
    )
    return TagReassignmentPair(first, second, (valves[0].id, valves[1].id))
