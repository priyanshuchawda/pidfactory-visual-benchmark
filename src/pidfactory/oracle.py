"""Graph-grounded question generation and typed answer derivation.

Every question is produced from the semantic graph and answered by an executable
program over typed process/signal projections. No language model and no OCR is
used as an answer source.
"""

from __future__ import annotations

import random
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from pidfactory.domain.graph import (
    count_components,
    direct_connection,
    enumerate_process_paths,
    find_process_path,
    outgoing_process_degree,
    process_predecessors,
    reachable,
    reachable_by_enumeration,
)
from pidfactory.domain.schema import (
    Component,
    ComponentType,
    DiagramGraph,
    EdgeKind,
    QuestionFamily,
)
from pidfactory.domain.seeding import stage_rng

QUESTION_TEMPLATE_VERSION = "m19_3_neutral_crossing_v2"


class AnswerType(StrEnum):
    BOOLEAN = "boolean"
    INTEGER = "integer"
    TAG = "tag"


ScalarAnswer = bool | int | str


class QuestionSpec(BaseModel):
    """A fully grounded question with an executable oracle program."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    family: QuestionFamily
    prompt: str
    answer: ScalarAnswer
    answer_type: AnswerType
    accepted_answers: tuple[ScalarAnswer, ...]
    solution: str
    program: str
    arguments: dict[str, object] = Field(default_factory=dict)
    component_ids: tuple[str, ...] = ()
    edge_ids: tuple[str, ...] = ()
    difficulty: dict[str, int] = Field(default_factory=dict)

    def grounding_dict(self) -> dict[str, object]:
        """Return the serializable oracle/evidence portion of the question."""
        return {
            "family": self.family.value,
            "program": self.program,
            "arguments": self.arguments,
            "component_ids": list(self.component_ids),
            "edge_ids": list(self.edge_ids),
            "difficulty": dict(self.difficulty),
        }


def _components_of(graph: DiagramGraph, component_type: ComponentType) -> list[Component]:
    return sorted(
        (component for component in graph.components if component.type is component_type),
        key=lambda item: item.id,
    )


def _component_by_id(graph: DiagramGraph, component_id: str) -> Component | None:
    return graph.component_map().get(component_id)


def _difficulty(
    graph: DiagramGraph,
    *,
    hops: int = 1,
    instrument_steps: int = 0,
    crossings: int | None = None,
) -> dict[str, int]:
    raw_crossings = graph.metadata.get("crossing_ids", [])
    crossing_count = (
        crossings
        if crossings is not None
        else len(raw_crossings)
        if isinstance(raw_crossings, list)
        else 0
    )
    process_edges = [
        connection for connection in graph.connections if connection.kind is EdgeKind.PROCESS_PIPE
    ]
    owner_out_degree: dict[str, int] = {}
    for connection in process_edges:
        owner = graph.endpoint_owner_id(connection.source)
        owner_out_degree[owner] = owner_out_degree.get(owner, 0) + 1
    structural_complexity = 1 + len(graph.junctions) + max(owner_out_degree.values(), default=0)
    return {
        "hops": hops,
        "relevant_branches": sum(
            1
            for connection in process_edges
            if connection.service in {"upper branch", "lower branch", "main route", "bypass route"}
        ),
        "crossings": crossing_count,
        "label_density": len(graph.components) + len(graph.junctions),
        "instrument_steps": instrument_steps,
        "number_of_candidate_answers": len(graph.components),
        "structural_complexity": structural_complexity,
    }


def _spec(
    *,
    family: QuestionFamily,
    prompt: str,
    answer: ScalarAnswer,
    answer_type: AnswerType,
    solution: str,
    program: str,
    arguments: dict[str, object],
    component_ids: tuple[str, ...] = (),
    edge_ids: tuple[str, ...] = (),
    difficulty: dict[str, int] | None = None,
) -> QuestionSpec:
    return QuestionSpec(
        family=family,
        prompt=prompt,
        answer=answer,
        answer_type=answer_type,
        accepted_answers=(answer,),
        solution=solution,
        program=program,
        arguments=arguments,
        component_ids=component_ids,
        edge_ids=edge_ids,
        difficulty=difficulty or {},
    )


def make_count(graph: DiagramGraph, rng: random.Random) -> QuestionSpec | None:
    """Generate an object-count question for a visible component type."""
    choices = [
        (ComponentType.PUMP, "pumps"),
        (ComponentType.VALVE, "plain valves"),
        (ComponentType.VESSEL, "vessels"),
        (ComponentType.EXCHANGER, "exchangers"),
        (ComponentType.CONTROL_VALVE, "control valves"),
    ]
    candidates = [
        (component_type, label)
        for component_type, label in choices
        if count_components(graph, component_type) > 0
    ]
    if not candidates:
        return None
    component_type, label = rng.choice(candidates)
    count = count_components(graph, component_type)
    ids = tuple(component.id for component in _components_of(graph, component_type))
    return _spec(
        family=QuestionFamily.COUNT,
        prompt=f"How many {label} are drawn on this schematic?",
        answer=count,
        answer_type=AnswerType.INTEGER,
        solution=f"The drawing contains {count} depicted {label}.",
        program="count_components",
        arguments={"component_type": component_type.value},
        component_ids=ids,
        difficulty=_difficulty(graph),
    )


def make_tag(graph: DiagramGraph, rng: random.Random) -> QuestionSpec | None:
    """Generate a tag-grounding question from a process predecessor."""
    pumps = _components_of(graph, ComponentType.PUMP)
    if not pumps:
        return None
    pump = rng.choice(pumps)
    predecessors = sorted(
        (
            node_id
            for node_id in process_predecessors(graph, pump.id)
            if node_id in graph.component_map()
        ),
        key=str,
    )
    if not predecessors:
        return None
    source = _component_by_id(graph, predecessors[0])
    if source is None:
        return None
    return _spec(
        family=QuestionFamily.TAG,
        prompt=(
            f"What tag is printed on the component directly upstream of pump "
            f"{pump.tag} along the depicted process pipe?"
        ),
        answer=source.tag,
        answer_type=AnswerType.TAG,
        solution=f"The process pipe immediately feeding {pump.tag} leaves {source.tag}.",
        program="tag_of_process_predecessor",
        arguments={"pump_id": pump.id},
        component_ids=(pump.id, source.id),
        difficulty=_difficulty(graph, hops=1),
    )


def make_direct(graph: DiagramGraph, rng: random.Random) -> QuestionSpec | None:
    """Generate a directly-connected question (positive or negative)."""
    components = sorted(graph.components, key=lambda item: item.id)
    if len(components) < 2:
        return None
    want_positive = rng.random() < 0.5
    pipes = [
        connection for connection in graph.connections if connection.kind is EdgeKind.PROCESS_PIPE
    ]
    positive_pairs = [
        (
            graph.endpoint_owner_id(connection.source),
            graph.endpoint_owner_id(connection.target),
            connection.id,
        )
        for connection in pipes
        if graph.endpoint_owner_id(connection.source) in graph.component_map()
        and graph.endpoint_owner_id(connection.target) in graph.component_map()
    ]
    if want_positive and positive_pairs:
        source_id, target_id, edge_id = rng.choice(positive_pairs)
        answer = True
        solution = (
            f"A single depicted process pipe ({edge_id}) joins {source_id} and {target_id} "
            "directly, without an intermediate component."
        )
    else:
        all_ids = [component.id for component in components]
        negative_pairs = [
            (source_id, target_id)
            for index, source_id in enumerate(all_ids)
            for target_id in all_ids[index + 1 :]
            if not direct_connection(graph, source_id, target_id)
        ]
        if not negative_pairs:
            return None
        source_id, target_id = rng.choice(negative_pairs)
        answer = False
        edge_id = ""
        solution = (
            f"No single depicted process pipe joins {source_id} and {target_id} directly; "
            "they are separated by other components or junctions."
        )
    source = graph.component_map()[source_id]
    target = graph.component_map()[target_id]
    edge_ids = (edge_id,) if edge_id else ()
    return _spec(
        family=QuestionFamily.DIRECT,
        prompt=(
            f"Is {source.tag} directly joined to {target.tag} by a single drawn "
            "process pipe (with no component in between)?"
        ),
        answer=answer,
        answer_type=AnswerType.BOOLEAN,
        solution=solution,
        program="direct_process_connection",
        arguments={"node_a": source_id, "node_b": target_id},
        component_ids=(source_id, target_id),
        edge_ids=edge_ids,
        difficulty=_difficulty(graph),
    )


def make_path(graph: DiagramGraph, rng: random.Random) -> QuestionSpec | None:
    """Generate a directed process-reachability question."""
    inlets = _components_of(graph, ComponentType.INLET)
    outlets = _components_of(graph, ComponentType.OUTLET)
    if not inlets or not outlets:
        return None
    want_positive = rng.random() < 0.5
    if want_positive:
        source = rng.choice(inlets)
        targets = [outlet for outlet in outlets if reachable(graph, source.id, outlet.id)]
        if not targets:
            return None
        target = rng.choice(targets)
        answer = True
    else:
        pairs = [
            (source, target)
            for source in inlets
            for target in outlets
            if not reachable(graph, source.id, target.id)
        ]
        if not pairs:
            return None
        source, target = rng.choice(pairs)
        answer = False
    if reachable(graph, source.id, target.id) != reachable_by_enumeration(
        graph, source.id, target.id
    ):
        return None
    return _spec(
        family=QuestionFamily.PATH,
        prompt=(
            f"Following the drawn design-direction arrows, does a process-piping route "
            f"exist from {source.tag} to {target.tag}?"
        ),
        answer=answer,
        answer_type=AnswerType.BOOLEAN,
        solution=(
            f"The depicted solid process-pipe network {'does' if answer else 'does not'} "
            f"provide a directed route from {source.tag} to {target.tag}. "
            "Signal and measurement lines are not process pipes."
        ),
        program="reachable_process",
        arguments={"source_id": source.id, "target_id": target.id},
        component_ids=(source.id, target.id),
        difficulty=_difficulty(graph, hops=3),
    )


def make_shortest_route_length(graph: DiagramGraph, rng: random.Random) -> QuestionSpec | None:
    """Ask for process-pipe segment count on the shortest depicted route."""
    inlets = _components_of(graph, ComponentType.INLET)
    outlets = _components_of(graph, ComponentType.OUTLET)
    pairs = [
        (source, target)
        for source in inlets
        for target in outlets
        if reachable(graph, source.id, target.id)
    ]
    if not pairs:
        return None
    source, target = rng.choice(pairs)
    route = find_process_path(graph, source.id, target.id)
    if route is None:
        return None
    distance = len(route[1])
    return _spec(
        family=QuestionFamily.PATH,
        prompt=(
            f"On the shortest depicted process-piping route following the arrows, "
            f"how many pipe segments connect {source.tag} to {target.tag}? Give an integer."
        ),
        answer=distance,
        answer_type=AnswerType.INTEGER,
        solution=f"The shortest directed route uses {distance} process-pipe segments.",
        program="shortest_process_route_length",
        arguments={"source_id": source.id, "target_id": target.id},
        component_ids=tuple(route[0]),
        edge_ids=tuple(route[1]),
        difficulty=_difficulty(graph, hops=distance),
    )


def make_bypass(graph: DiagramGraph, rng: random.Random) -> QuestionSpec | None:
    """Generate a route-avoidance question for split/bypass patterns."""
    junctions = sorted(graph.junctions, key=lambda item: item.id)
    inlets = _components_of(graph, ComponentType.INLET)
    outlets = _components_of(graph, ComponentType.OUTLET)
    if not junctions or not inlets or not outlets:
        return None
    source = inlets[0]
    targets = [outlet for outlet in outlets if reachable(graph, source.id, outlet.id)]
    if not targets:
        return None
    target = targets[0]

    avoid_candidates: list[tuple[str, str, bool]] = []
    for component in graph.components:
        if component.type in {ComponentType.INLET, ComponentType.OUTLET}:
            continue
        avoids_possible = reachable(graph, source.id, target.id, avoid={component.id})
        avoid_candidates.append((component.id, component.tag, avoids_possible))
    for junction in junctions:
        avoids_possible = reachable(graph, source.id, target.id, avoid={junction.id})
        avoid_candidates.append((junction.id, junction.tag, avoids_possible))

    if not avoid_candidates:
        return None
    true_cases = [item for item in avoid_candidates if item[2]]
    false_cases = [item for item in avoid_candidates if not item[2]]
    want_positive = rng.random() < 0.5
    pool = true_cases if want_positive and true_cases else false_cases
    if not pool:
        pool = true_cases or false_cases
    avoid_id, avoid_tag, can_avoid = rng.choice(pool)
    if reachable(graph, source.id, target.id, avoid={avoid_id}) != reachable_by_enumeration(
        graph, source.id, target.id, avoid={avoid_id}
    ):
        return None
    return _spec(
        family=QuestionFamily.BYPASS,
        prompt=(
            f"Is there a depicted process-piping route from {source.tag} to {target.tag} "
            f"that does not pass through {avoid_tag}?"
        ),
        answer=can_avoid,
        answer_type=AnswerType.BOOLEAN,
        solution=(
            f"Avoiding {avoid_tag}, a depicted process route "
            f"{'still exists' if can_avoid else 'does not exist'} between {source.tag} "
            f"and {target.tag}. This concerns drawn routes only, not valve states."
        ),
        program="exists_path_avoiding",
        arguments={"source_id": source.id, "target_id": target.id, "avoid_id": avoid_id},
        component_ids=(source.id, target.id, avoid_id),
        difficulty=_difficulty(graph, hops=3),
    )


def make_branch(graph: DiagramGraph, rng: random.Random) -> QuestionSpec | None:
    """Generate a branch-degree question for an explicit junction."""
    junctions = sorted(graph.junctions, key=lambda item: item.id)
    if not junctions:
        return None
    junction = rng.choice(junctions)
    degree = outgoing_process_degree(graph, junction.id)
    if degree < 1:
        return None
    return _spec(
        family=QuestionFamily.BRANCH,
        prompt=f"How many process-pipe branches leave junction {junction.tag} in the drawn direction?",
        answer=degree,
        answer_type=AnswerType.INTEGER,
        solution=(
            f"Junction {junction.tag} has {degree} outgoing drawn process-pipe "
            "connection(s); visual crossings without a dot are not counted."
        ),
        program="outgoing_process_degree",
        arguments={"junction_id": junction.id},
        component_ids=(junction.id,),
        difficulty=_difficulty(graph, hops=1),
    )


def make_branch_route_comparison(graph: DiagramGraph, rng: random.Random) -> QuestionSpec | None:
    """Compare segment counts for two unique routes between a split and merge."""
    split_merge_pairs = [
        (split, merge)
        for split in graph.junctions
        if split.kind == "tee"
        for merge in graph.junctions
        if merge.kind == "merge"
    ]
    for split, merge in split_merge_pairs:
        routes = enumerate_process_paths(graph, split.id, merge.id, max_paths=65)
        if len(routes) != 2:
            continue
        branch_components: list[set[str]] = []
        for nodes, _ in routes:
            branch_components.append(set(nodes) & set(graph.component_map()))
        first_only = branch_components[0] - branch_components[1]
        second_only = branch_components[1] - branch_components[0]
        if not first_only or not second_only or len(routes[0][1]) == len(routes[1][1]):
            continue
        route_a_index = rng.choice((0, 1))
        route_b_index = 1 - route_a_index
        ids_a = sorted(branch_components[route_a_index] - branch_components[route_b_index])
        ids_b = sorted(branch_components[route_b_index] - branch_components[route_a_index])
        if not ids_a or not ids_b:
            continue
        component_a = graph.component_map()[rng.choice(ids_a)]
        component_b = graph.component_map()[rng.choice(ids_b)]
        longer = len(routes[route_a_index][1]) > len(routes[route_b_index][1])
        all_nodes = tuple(sorted(set(routes[0][0]) | set(routes[1][0])))
        all_edges = tuple(sorted(set(routes[0][1]) | set(routes[1][1])))
        return _spec(
            family=QuestionFamily.BRANCH,
            prompt=(
                f"Between junctions {split.tag} and {merge.tag}, does the depicted route "
                f"through {component_a.tag} use more process-pipe segments than the "
                f"route through {component_b.tag}?"
            ),
            answer=longer,
            answer_type=AnswerType.BOOLEAN,
            solution=(
                f"The route through {component_a.tag} uses {len(routes[route_a_index][1])} "
                f"segments; the route through {component_b.tag} uses "
                f"{len(routes[route_b_index][1])}."
            ),
            program="compare_branch_route_lengths",
            arguments={
                "split_id": split.id,
                "merge_id": merge.id,
                "branch_a_id": component_a.id,
                "branch_b_id": component_b.id,
            },
            component_ids=all_nodes,
            edge_ids=all_edges,
            difficulty=_difficulty(graph, hops=max(len(route[1]) for route in routes)),
        )
    return None


def make_instrument(graph: DiagramGraph, rng: random.Random) -> QuestionSpec | None:
    """Generate a measurement-association question."""
    vessels = _components_of(graph, ComponentType.VESSEL)
    transmitters = _components_of(graph, ComponentType.PRESSURE_TRANSMITTER)
    links = [
        connection
        for connection in graph.connections
        if connection.kind is EdgeKind.MEASUREMENT_LINK
    ]
    if not vessels or not transmitters or not links:
        return None
    link = rng.choice(links)
    vessel_id = graph.endpoint_owner_id(link.source)
    transmitter_id = graph.endpoint_owner_id(link.target)
    vessel = _component_by_id(graph, vessel_id)
    transmitter = _component_by_id(graph, transmitter_id)
    if vessel is None or transmitter is None:
        return None
    return _spec(
        family=QuestionFamily.INSTRUMENT,
        prompt=f"Which pressure transmitter is attached to vessel {vessel.tag} by the dotted measurement line?",
        answer=transmitter.tag,
        answer_type=AnswerType.TAG,
        solution=(
            f"The green dotted measurement link runs from {vessel.tag} to transmitter "
            f"{transmitter.tag}."
        ),
        program="measurement_target",
        arguments={"vessel_id": vessel.id},
        component_ids=(vessel.id, transmitter.id),
        edge_ids=(link.id,),
        difficulty=_difficulty(graph, instrument_steps=1),
    )


def make_control(graph: DiagramGraph, rng: random.Random) -> QuestionSpec | None:
    """Generate a control-signal relation question."""
    controllers = _components_of(graph, ComponentType.CONTROLLER)
    control_valves = _components_of(graph, ComponentType.CONTROL_VALVE)
    signals = [
        connection for connection in graph.connections if connection.kind is EdgeKind.CONTROL_SIGNAL
    ]
    if not controllers or not control_valves or not signals:
        return None
    signal = rng.choice(signals)
    source_id = graph.endpoint_owner_id(signal.source)
    controller = _component_by_id(graph, source_id)
    if controller is None or controller.type is not ComponentType.CONTROLLER:
        controllers_signals = [
            item
            for item in signals
            if graph.endpoint_owner_id(item.source) in {c.id for c in controllers}
        ]
        if not controllers_signals:
            return None
        signal = rng.choice(controllers_signals)
        source_id = graph.endpoint_owner_id(signal.source)
        controller = graph.component_map()[source_id]
    target_id = graph.endpoint_owner_id(signal.target)
    target = _component_by_id(graph, target_id)
    if target is None:
        return None
    return _spec(
        family=QuestionFamily.CONTROL,
        prompt=(f"Which controller sends the blue dashed control signal to valve {target.tag}?"),
        answer=controller.tag,
        answer_type=AnswerType.TAG,
        solution=(
            f"The blue dashed control-signal line from controller {controller.tag} "
            f"terminates at {target.tag}."
        ),
        program="control_signal_source",
        arguments={"valve_id": target.id},
        component_ids=(controller.id, target.id),
        edge_ids=(signal.id,),
        difficulty=_difficulty(graph, instrument_steps=2),
    )


def make_crossing(graph: DiagramGraph, rng: random.Random) -> QuestionSpec | None:
    """Generate a connected-vs-crossing question using an explicit marker."""
    raw_crossings = graph.metadata.get("crossing_ids", [])
    crossing_ids = (
        [item for item in raw_crossings if isinstance(item, str)]
        if isinstance(raw_crossings, list)
        else []
    )
    if crossing_ids:
        marker = rng.choice(crossing_ids)
        answer = False
        solution = (
            f"Marker {marker} is drawn as a small X, which the legend defines as a "
            "non-connected line crossing; there is no junction there."
        )
        return _spec(
            family=QuestionFamily.CROSSING,
            prompt=f"Are the two process lines connected at marker {marker}?",
            answer=answer,
            answer_type=AnswerType.BOOLEAN,
            solution=solution,
            program="marker_has_junction",
            arguments={"marker_id": marker},
            difficulty=_difficulty(graph, crossings=1),
        )
    if graph.junctions:
        junction = rng.choice(sorted(graph.junctions, key=lambda item: item.id))
        return _spec(
            family=QuestionFamily.CROSSING,
            prompt=f"Do the process lines connect at marker {junction.tag}?",
            answer=True,
            answer_type=AnswerType.BOOLEAN,
            solution=f"{junction.tag} is an explicit filled-dot process junction.",
            program="marker_has_junction",
            arguments={"marker_id": junction.id},
            component_ids=(junction.id,),
            difficulty=_difficulty(graph),
        )
    return None


GENERATORS = {
    QuestionFamily.COUNT: make_count,
    QuestionFamily.TAG: make_tag,
    QuestionFamily.DIRECT: make_direct,
    QuestionFamily.PATH: make_path,
    QuestionFamily.BYPASS: make_bypass,
    QuestionFamily.BRANCH: make_branch,
    QuestionFamily.INSTRUMENT: make_instrument,
    QuestionFamily.CONTROL: make_control,
    QuestionFamily.CROSSING: make_crossing,
}


def generate_question(
    graph: DiagramGraph,
    families: tuple[QuestionFamily, ...],
    *,
    seed: int,
    sample_index: int,
    preferred_family: QuestionFamily | None = None,
    grammar_profile: str = "legacy_v1",
) -> QuestionSpec | None:
    """Select an applicable family, trying *preferred_family* first when given.

    The fallback order remains deterministic rotated order so a graph that
    cannot answer the quota family still produces a valid, traceable task.
    """
    rng = stage_rng(seed, sample_index, "question")
    ordered = sorted(families, key=lambda item: item.value)
    offset = rng.randrange(len(ordered))
    rotated = ordered[offset:] + ordered[:offset]
    if preferred_family is not None and preferred_family in ordered:
        rotated = [preferred_family, *[item for item in rotated if item != preferred_family]]
    for family in rotated:
        generator = GENERATORS.get(family)
        if generator is None:
            continue
        if grammar_profile == "expanded_v2" and family is QuestionFamily.PATH:
            candidates = [make_shortest_route_length, make_path]
            rng.shuffle(candidates)
            for candidate in candidates:
                spec = candidate(graph, rng)
                if spec is not None:
                    return spec
            continue
        if grammar_profile == "expanded_v2" and family is QuestionFamily.BRANCH:
            candidates = [make_branch_route_comparison, make_branch]
            rng.shuffle(candidates)
            for candidate in candidates:
                spec = candidate(graph, rng)
                if spec is not None:
                    return spec
            continue
        spec = generator(graph, rng)
        if spec is not None:
            return spec
    return None


def normalize_answer(value: object, answer_type: AnswerType) -> ScalarAnswer | None:
    """Normalize a model response to the declared typed answer, or return None."""
    if answer_type is AnswerType.BOOLEAN:
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            token = value.strip().lower()
            if token in {"yes", "true", "1"}:
                return True
            if token in {"no", "false", "0"}:
                return False
        return None
    if answer_type is AnswerType.INTEGER:
        if isinstance(value, bool):
            return None
        if isinstance(value, int):
            return value
        if isinstance(value, str):
            try:
                return int(value.strip())
            except ValueError:
                return None
        return None
    if isinstance(value, str):
        return " ".join(value.strip().upper().replace("_", "-").split())
    return None


def answer_matches(spec: QuestionSpec, normalized: ScalarAnswer | None) -> bool:
    """Return whether a normalized answer matches any accepted reference."""
    if normalized is None:
        return False
    expected = {normalize_answer(item, spec.answer_type) for item in spec.accepted_answers}
    return normalized in expected


def question_spec_from_task(task: object) -> QuestionSpec:
    """Reconstruct the stored oracle spec from a serialized task record."""
    from pidfactory.task_schema import BenchmarkTask

    if not isinstance(task, BenchmarkTask):
        task = BenchmarkTask.model_validate(task)
    return QuestionSpec(
        family=QuestionFamily(str(task.question_family)),
        prompt=task.question,
        answer=task.answer,
        answer_type=AnswerType(str(task.answer_type)),
        accepted_answers=tuple(task.accepted_answers),
        solution=task.solution,
        program=str(task.oracle.get("program", "")),
        arguments=dict(task.oracle.get("arguments", {})),
        component_ids=tuple(task.visual_evidence.get("component_ids", ())),
        edge_ids=tuple(task.visual_evidence.get("edge_ids", ())),
        difficulty=dict(task.difficulty),
    )
