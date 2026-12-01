"""Graph-certified intervention families for controlled reachability experiments."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import product

from pidfactory.canonical import canonical_hash
from pidfactory.domain.patterns import _exchanger, _finish, _pipe, _pump, _terminal
from pidfactory.domain.schema import (
    ComponentType,
    DiagramGraph,
    Endpoint,
    Junction,
    PatternId,
    QuestionFamily,
)
from pidfactory.oracle import AnswerType, QuestionSpec
from pidfactory.oracle_registry import evaluate_oracle


@dataclass(frozen=True)
class ReachabilityVariant:
    """One valid graph variant and its same-wording executable question."""

    state: tuple[bool, bool, bool]
    graph: DiagramGraph
    question: QuestionSpec
    expected_answer: bool
    graph_hash: str


@dataclass(frozen=True)
class ReachabilityInterventionFamily:
    """A complete three-variable truth table derived from compiled graph variants."""

    variable_edge_ids: tuple[str, str, str]
    expression: str
    variants: tuple[ReachabilityVariant, ...]

    def answer_vector(self) -> tuple[bool, ...]:
        return tuple(item.expected_answer for item in self.variants)


def _fingerprint_base_graph(base: int) -> tuple[DiagramGraph, tuple[str, str, str]]:
    """Construct one connected process network with three reversible junction links."""
    inlet = _terminal(f"IN-{base}", outlet=False)
    pump = _pump(f"P-{base + 41}")
    exchanger = _exchanger(f"E-{base + 73}")
    outlet = _terminal(f"OUT-{base + 907}", outlet=True)
    junctions = (
        Junction(id="JF001", tag=f"M-{base + 101}", kind="tee"),
        Junction(id="JF002", tag=f"M-{base + 103}", kind="tee"),
        Junction(id="JF003", tag=f"M-{base + 107}", kind="merge"),
        Junction(id="JF004", tag=f"M-{base + 109}", kind="tee"),
        Junction(id="JF005", tag=f"M-{base + 113}", kind="merge"),
        Junction(id="JF006", tag=f"M-{base + 127}", kind="tee"),
        Junction(id="JF007", tag=f"M-{base + 131}", kind="merge"),
    )

    def port(component_id: str, name: str) -> Endpoint:
        return Endpoint(kind="port", id=f"{component_id}.{name}")

    def junction(junction_id: str) -> Endpoint:
        return Endpoint(kind="junction", id=junction_id)

    connections = (
        _pipe(1, port(inlet.id, "out"), junction("JF001")),
        _pipe(2, junction("JF001"), junction("JF002"), "intervention A"),
        _pipe(3, junction("JF002"), junction("JF004")),
        _pipe(4, junction("JF004"), junction("JF005"), "intervention B"),
        _pipe(5, junction("JF005"), port(pump.id, "suction")),
        _pipe(6, port(pump.id, "discharge"), junction("JF003")),
        _pipe(7, junction("JF002"), junction("JF006")),
        _pipe(8, junction("JF006"), junction("JF007"), "intervention C"),
        _pipe(9, junction("JF007"), port(exchanger.id, "in")),
        _pipe(10, port(exchanger.id, "out"), junction("JF003")),
        _pipe(11, junction("JF003"), port(outlet.id, "in")),
    )
    hints = {
        inlet.id: (100.0, 550.0),
        "JF001": (300.0, 550.0),
        "JF002": (600.0, 550.0),
        "JF004": (850.0, 360.0),
        "JF005": (1150.0, 360.0),
        pump.id: (1400.0, 360.0),
        "JF006": (850.0, 740.0),
        "JF007": (1150.0, 740.0),
        exchanger.id: (1400.0, 740.0),
        "JF003": (1750.0, 550.0),
        outlet.id: (2000.0, 550.0),
    }
    graph = _finish(
        pattern=PatternId.SHARED_PARALLEL,
        base=base,
        components=(inlet, pump, exchanger, outlet),
        junctions=junctions,
        connections=connections,
        hints=hints,
        assumptions=(
            "Three directed junction links are independently reoriented for a synthetic intervention experiment.",
            "Direction changes describe graph edits only; no valve states or process behavior are modeled.",
            "The pump and exchanger branches are schematic alternatives, not a physical process design.",
        ),
    )
    return graph, ("L002", "L004", "L008")


def _toggle_edge_direction(
    graph: DiagramGraph, variable_edges: tuple[str, str, str], state: tuple[bool, bool, bool]
) -> DiagramGraph:
    state_by_edge = dict(zip(variable_edges, state, strict=True))
    connections = tuple(
        edge.model_copy(update={"source": edge.target, "target": edge.source})
        if edge.id in state_by_edge and not state_by_edge[edge.id]
        else edge
        for edge in graph.connections
    )
    return graph.model_copy(update={"connections": connections}).with_computed_occupancy()


def make_reachability_intervention_family(
    seed: int, *, base: int = 4100
) -> ReachabilityInterventionFamily:
    """Construct and certify all eight variants of A AND (B OR C).

    Each variable reverses one junction-to-junction connection. The undirected
    network, labels, component placement and question remain fixed; only three
    arrow directions change. The question answer must satisfy the expression
    derived from the resulting directed graph in every state.
    """
    if seed < 0:
        raise ValueError("seed must be non-negative")
    graph, variable_edges = _fingerprint_base_graph(base + seed % 7000)
    source = next(item for item in graph.components if item.type is ComponentType.INLET)
    target = next(item for item in graph.components if item.type is ComponentType.OUTLET)
    variants: list[ReachabilityVariant] = []
    for raw_state in product((False, True), repeat=3):
        state = (raw_state[0], raw_state[1], raw_state[2])
        variant_graph = _toggle_edge_direction(graph, variable_edges, state)
        expected = bool(state[0] and (state[1] or state[2]))
        arguments: dict[str, object] = {"source_id": source.id, "target_id": target.id}
        result = evaluate_oracle(variant_graph, "reachable_process", arguments)
        if result.answer is not expected:
            raise ValueError(f"intervention state {state} disagrees with A AND (B OR C)")
        question = QuestionSpec(
            family=QuestionFamily.PATH,
            prompt=f"Is there a directed process-piping route from {source.tag} to {target.tag}?",
            answer=expected,
            answer_type=AnswerType.BOOLEAN,
            accepted_answers=(expected,),
            solution=(
                f"A directed process-piping route {'exists' if expected else 'does not exist'} "
                "in the depicted graph."
            ),
            program="reachable_process",
            arguments=arguments,
            component_ids=result.component_ids,
            edge_ids=result.edge_ids,
            difficulty={"intervention_variables": 3},
        )
        variants.append(
            ReachabilityVariant(
                state=state,
                graph=variant_graph,
                question=question,
                expected_answer=expected,
                graph_hash=canonical_hash(variant_graph.model_dump(mode="json")),
            )
        )
    family = ReachabilityInterventionFamily(
        variable_edge_ids=variable_edges,
        expression="A AND (B OR C)",
        variants=tuple(variants),
    )
    if len(family.variants) != 8 or len(set(family.answer_vector())) != 2:
        raise ValueError("reachability intervention family is incomplete")
    return family
