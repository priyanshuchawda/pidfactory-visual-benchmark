"""Reviewed, explicitly scoped process pattern contracts.

Each builder returns a small connected graph with typed ports, explicit junctions,
and layout hints. Layout hints are metadata only and are excluded from semantic
graph hashing. These are educational schematics, not plant designs.
"""

from __future__ import annotations

import random
from collections.abc import Callable
from typing import Literal

from pidfactory.domain.schema import (
    Component,
    ComponentType,
    Connection,
    DiagramGraph,
    EdgeKind,
    Endpoint,
    Junction,
    PatternId,
    Port,
    PortMedium,
    PortRole,
)
from pidfactory.domain.symbol_legend import DRAWING_PROFILE, SYMBOL_LEGEND_VERSION

PortDef = tuple[str, PortRole, PortMedium, Literal["left", "right", "top", "bottom"]]
Builder = Callable[[int, random.Random], DiagramGraph]

PROCESS_IN = (PortRole.PROCESS_IN, PortMedium.PROCESS)
PROCESS_OUT = (PortRole.PROCESS_OUT, PortMedium.PROCESS)
SIGNAL = (PortMedium.SIGNAL,)


def _id(tag: str) -> str:
    return tag.replace("-", "")


def _port(component_id: str, suffix: str, port_def: PortDef) -> Port:
    _name, role, medium, side = port_def
    return Port(
        id=f"{component_id}.{suffix}",
        component_id=component_id,
        role=role,
        medium=medium,
        side=side,
    )


def _component(
    component_type: ComponentType,
    tag: str,
    port_defs: tuple[PortDef, ...],
    *,
    role: str = "",
    attributes: dict[str, str] | None = None,
) -> Component:
    component_id = _id(tag)
    return Component(
        id=component_id,
        type=component_type,
        tag=tag,
        ports=tuple(_port(component_id, port_def[0], port_def) for port_def in port_defs),
        role=role,
        attributes=attributes or {},
    )


def _port_endpoint(component_id: str, suffix: str) -> Endpoint:
    return Endpoint(kind="port", id=f"{component_id}.{suffix}")


def _junction_endpoint(junction_id: str) -> Endpoint:
    return Endpoint(kind="junction", id=junction_id)


def _pipe(index: int, source: Endpoint, target: Endpoint, service: str = "process") -> Connection:
    return Connection(
        id=f"L{index:03d}",
        kind=EdgeKind.PROCESS_PIPE,
        source=source,
        target=target,
        service=service,
    )


def _link(index: int, source: Endpoint, target: Endpoint) -> Connection:
    return Connection(
        id=f"M{index:03d}",
        kind=EdgeKind.MEASUREMENT_LINK,
        source=source,
        target=target,
        design_direction=False,
        service="measurement",
    )


def _signal(index: int, source: Endpoint, target: Endpoint) -> Connection:
    return Connection(
        id=f"S{index:03d}",
        kind=EdgeKind.CONTROL_SIGNAL,
        source=source,
        target=target,
        service="control",
    )


def _vessel(tag: str, *, measurement: bool = True) -> Component:
    port_defs: tuple[PortDef, ...] = (
        ("in", *PROCESS_IN, "left"),
        ("out", *PROCESS_OUT, "right"),
    )
    if measurement:
        port_defs += (("meas", PortRole.MEASUREMENT, *SIGNAL, "top"),)
    return _component(ComponentType.VESSEL, tag, port_defs, role="buffer vessel")


def _pump(tag: str) -> Component:
    return _component(
        ComponentType.PUMP,
        tag,
        (
            ("suction", *PROCESS_IN, "left"),
            ("discharge", *PROCESS_OUT, "right"),
        ),
        role="transfer pump",
        attributes={"state": "unknown"},
    )


def _valve(tag: str, *, control: bool = False) -> Component:
    port_defs: tuple[PortDef, ...] = (
        ("in", *PROCESS_IN, "left"),
        ("out", *PROCESS_OUT, "right"),
    )
    if control:
        port_defs += (("signal", PortRole.SIGNAL_IN, *SIGNAL, "top"),)
    return _component(
        ComponentType.CONTROL_VALVE if control else ComponentType.VALVE,
        tag,
        port_defs,
        role="control valve" if control else "isolation valve",
        attributes={"current_state": "unknown"},
    )


def _terminal(tag: str, *, outlet: bool) -> Component:
    component_type = ComponentType.OUTLET if outlet else ComponentType.INLET
    port_def: PortDef = (
        ("out", *PROCESS_OUT, "right") if not outlet else ("in", *PROCESS_IN, "left")
    )
    return _component(component_type, tag, (port_def,), role="drawing boundary")


def _exchanger(tag: str) -> Component:
    return _component(
        ComponentType.EXCHANGER,
        tag,
        (
            ("in", *PROCESS_IN, "left"),
            ("out", *PROCESS_OUT, "right"),
        ),
        role="single-circuit schematic exchanger",
        attributes={"circuits": "1-simplified"},
    )


def _transmitter(tag: str) -> Component:
    return _component(
        ComponentType.PRESSURE_TRANSMITTER,
        tag,
        (
            ("meas", PortRole.MEASUREMENT, *SIGNAL, "bottom"),
            ("out", PortRole.SIGNAL_OUT, *SIGNAL, "right"),
        ),
        role="pressure transmitter",
    )


def _controller(tag: str) -> Component:
    return _component(
        ComponentType.CONTROLLER,
        tag,
        (
            ("in", PortRole.SIGNAL_IN, *SIGNAL, "left"),
            ("out", PortRole.SIGNAL_OUT, *SIGNAL, "right"),
        ),
        role="indicating controller",
    )


def _finish(
    *,
    pattern: PatternId,
    base: int,
    components: tuple[Component, ...],
    junctions: tuple[Junction, ...],
    connections: tuple[Connection, ...],
    hints: dict[str, tuple[float, float]],
    assumptions: tuple[str, ...],
    waypoints: dict[str, tuple[tuple[float, float], ...]] | None = None,
    crossing_ids: tuple[str, ...] = (),
) -> DiagramGraph:
    metadata: dict[str, object] = {
        "layout_hints": {key: [x, y] for key, (x, y) in hints.items()},
        "route_waypoints": {
            key: [[x, y] for x, y in points] for key, points in (waypoints or {}).items()
        },
        "crossing_ids": list(crossing_ids),
    }
    return DiagramGraph(
        id=f"{pattern.value}-{base:03d}",
        pattern_id=pattern,
        components=components,
        junctions=junctions,
        connections=connections,
        assumptions=assumptions,
        profile=DRAWING_PROFILE,
        legend_version=SYMBOL_LEGEND_VERSION,
        metadata=metadata,
    ).with_computed_occupancy()


def build_transfer(base: int, _rng: random.Random) -> DiagramGraph:
    """Vessel -> isolation valve -> pump -> outlet."""
    v, xv, p, out = (f"V-{base}", f"XV-{base + 1}", f"P-{base + 2}", f"OUT-{base + 3}")
    components = (
        # A free typed measurement port makes this seed motif a legal host for
        # the measurement-association rewrite (a distinct educational variant).
        _vessel(v, measurement=True),
        _valve(xv),
        _pump(p),
        _terminal(out, outlet=True),
    )
    connections = (
        _pipe(1, _port_endpoint(_id(v), "out"), _port_endpoint(_id(xv), "in")),
        _pipe(2, _port_endpoint(_id(xv), "out"), _port_endpoint(_id(p), "suction")),
        _pipe(3, _port_endpoint(_id(p), "discharge"), _port_endpoint(_id(out), "in")),
    )
    return _finish(
        pattern=PatternId.TRANSFER,
        base=base,
        components=components,
        junctions=(),
        connections=connections,
        hints={
            _id(v): (170, 330),
            _id(xv): (390, 330),
            _id(p): (590, 330),
            _id(out): (820, 330),
        },
        assumptions=(
            "Schematic transfer only; no pump sizing or operating state is implied.",
            "Design arrow direction is a drawing convention, not observed flow.",
        ),
    )


def build_split_merge(base: int, _rng: random.Random) -> DiagramGraph:
    """One inlet splits through two process branches and merges at one outlet."""
    inlet, j1 = f"IN-{base}", f"J-{base + 1}"
    xv, p, j2, out = (
        f"XV-{base + 2}",
        f"P-{base + 3}",
        f"J-{base + 4}",
        f"OUT-{base + 5}",
    )
    components = (
        _terminal(inlet, outlet=False),
        _valve(xv),
        _pump(p),
        _terminal(out, outlet=True),
    )
    junctions = (
        Junction(id=_id(j1), tag=j1, kind="tee"),
        Junction(id=_id(j2), tag=j2, kind="merge"),
    )
    connections = (
        _pipe(1, _port_endpoint(_id(inlet), "out"), _junction_endpoint(_id(j1))),
        _pipe(2, _junction_endpoint(_id(j1)), _port_endpoint(_id(xv), "in"), "upper branch"),
        _pipe(3, _junction_endpoint(_id(j1)), _port_endpoint(_id(p), "suction"), "lower branch"),
        _pipe(4, _port_endpoint(_id(xv), "out"), _junction_endpoint(_id(j2)), "upper branch"),
        _pipe(5, _port_endpoint(_id(p), "discharge"), _junction_endpoint(_id(j2)), "lower branch"),
        _pipe(6, _junction_endpoint(_id(j2)), _port_endpoint(_id(out), "in")),
    )
    return _finish(
        pattern=PatternId.SPLIT_MERGE,
        base=base,
        components=components,
        junctions=junctions,
        connections=connections,
        hints={
            _id(inlet): (120, 330),
            _id(j1): (250, 330),
            _id(xv): (480, 220),
            _id(p): (480, 450),
            _id(j2): (700, 330),
            _id(out): (920, 330),
        },
        assumptions=(
            "Branching is represented by explicit first-class junctions.",
            "Both branches are depicted routes; no flow split fraction is implied.",
        ),
        waypoints={
            connections[1].id: ((250, 220), (440, 220)),
            connections[2].id: ((250, 450), (435, 450)),
            connections[3].id: ((600, 220), (600, 300), (690, 300), (690, 330)),
            connections[4].id: ((640, 450), (640, 360), (700, 360)),
        },
    )


def build_bypass(base: int, _rng: random.Random) -> DiagramGraph:
    """Main valve route with a depicted alternative bypass route."""
    inlet, j1, xv, j2, out = (
        f"IN-{base}",
        f"J-{base + 1}",
        f"XV-{base + 2}",
        f"J-{base + 3}",
        f"OUT-{base + 4}",
    )
    bypass = f"XV-{base + 5}"
    components = (
        _terminal(inlet, outlet=False),
        _valve(xv),
        _valve(bypass),
        _terminal(out, outlet=True),
    )
    junctions = (
        Junction(id=_id(j1), tag=j1, kind="tee"),
        Junction(id=_id(j2), tag=j2, kind="merge"),
    )
    connections = (
        _pipe(1, _port_endpoint(_id(inlet), "out"), _junction_endpoint(_id(j1))),
        _pipe(2, _junction_endpoint(_id(j1)), _port_endpoint(_id(xv), "in"), "main route"),
        _pipe(3, _port_endpoint(_id(xv), "out"), _junction_endpoint(_id(j2)), "main route"),
        _pipe(
            4,
            _junction_endpoint(_id(j1)),
            _port_endpoint(_id(bypass), "in"),
            "bypass route",
        ),
        _pipe(5, _port_endpoint(_id(bypass), "out"), _junction_endpoint(_id(j2)), "bypass route"),
        _pipe(6, _junction_endpoint(_id(j2)), _port_endpoint(_id(out), "in")),
    )
    return _finish(
        pattern=PatternId.BYPASS,
        base=base,
        components=components,
        junctions=junctions,
        connections=connections,
        hints={
            _id(inlet): (120, 350),
            _id(j1): (250, 350),
            _id(xv): (500, 400),
            _id(bypass): (500, 210),
            _id(j2): (730, 350),
            _id(out): (940, 350),
        },
        assumptions=(
            "Bypass questions concern depicted routes only, not valve open/closed state.",
            "Both branches join at an explicit merge junction.",
        ),
        waypoints={
            connections[1].id: ((250, 400), (460, 400)),
            connections[2].id: ((620, 400), (620, 380), (730, 380)),
            connections[3].id: ((250, 210), (460, 210)),
            connections[4].id: ((680, 210), (680, 320), (730, 320)),
        },
    )


def build_measurement_control(base: int, _rng: random.Random) -> DiagramGraph:
    """Vessel measurement and controller signal to a control valve."""
    v, cv, p, out = (
        f"V-{base}",
        f"CV-{base + 1}",
        f"P-{base + 2}",
        f"OUT-{base + 3}",
    )
    pt, pic = f"PT-{base + 4}", f"PIC-{base + 5}"
    components = (
        _vessel(v),
        _valve(cv, control=True),
        _pump(p),
        _terminal(out, outlet=True),
        _transmitter(pt),
        _controller(pic),
    )
    connections = (
        _pipe(1, _port_endpoint(_id(v), "out"), _port_endpoint(_id(cv), "in")),
        _pipe(2, _port_endpoint(_id(cv), "out"), _port_endpoint(_id(p), "suction")),
        _pipe(3, _port_endpoint(_id(p), "discharge"), _port_endpoint(_id(out), "in")),
        _link(1, _port_endpoint(_id(v), "meas"), _port_endpoint(_id(pt), "meas")),
        _signal(1, _port_endpoint(_id(pt), "out"), _port_endpoint(_id(pic), "in")),
        _signal(2, _port_endpoint(_id(pic), "out"), _port_endpoint(_id(cv), "signal")),
    )
    return _finish(
        pattern=PatternId.MEASUREMENT_CONTROL,
        base=base,
        components=components,
        junctions=(),
        connections=connections,
        hints={
            _id(v): (150, 390),
            _id(cv): (420, 390),
            _id(p): (620, 390),
            _id(out): (850, 390),
            _id(pt): (300, 220),
            _id(pic): (600, 170),
        },
        assumptions=(
            "Measurement and control arcs are not process pipes.",
            "Controller logic is symbolic; no tuning or control performance is implied.",
        ),
    )


def build_exchanger_bypass(base: int, _rng: random.Random) -> DiagramGraph:
    """Simplified exchanger route with a separate depicted bypass route."""
    inlet, j1, ex, j2, out = (
        f"IN-{base}",
        f"J-{base + 1}",
        f"E-{base + 2}",
        f"J-{base + 3}",
        f"OUT-{base + 4}",
    )
    bypass = f"XV-{base + 5}"
    components = (
        _terminal(inlet, outlet=False),
        _exchanger(ex),
        _valve(bypass),
        _terminal(out, outlet=True),
    )
    junctions = (
        Junction(id=_id(j1), tag=j1, kind="tee"),
        Junction(id=_id(j2), tag=j2, kind="merge"),
    )
    connections = (
        _pipe(1, _port_endpoint(_id(inlet), "out"), _junction_endpoint(_id(j1))),
        _pipe(2, _junction_endpoint(_id(j1)), _port_endpoint(_id(ex), "in"), "exchanger route"),
        _pipe(3, _port_endpoint(_id(ex), "out"), _junction_endpoint(_id(j2)), "exchanger route"),
        _pipe(
            4,
            _junction_endpoint(_id(j1)),
            _port_endpoint(_id(bypass), "in"),
            "bypass route",
        ),
        _pipe(5, _port_endpoint(_id(bypass), "out"), _junction_endpoint(_id(j2)), "bypass route"),
        _pipe(6, _junction_endpoint(_id(j2)), _port_endpoint(_id(out), "in")),
    )
    return _finish(
        pattern=PatternId.EXCHANGER_BYPASS,
        base=base,
        components=components,
        junctions=junctions,
        connections=connections,
        hints={
            _id(inlet): (120, 350),
            _id(j1): (250, 350),
            _id(ex): (520, 400),
            _id(bypass): (520, 200),
            _id(j2): (750, 350),
            _id(out): (950, 350),
        },
        assumptions=(
            "The exchanger is a single simplified process circuit for route reasoning.",
            "No heat duty, utility circuit, or thermal performance is represented.",
        ),
        waypoints={
            connections[1].id: ((250, 400), (460, 400)),
            connections[2].id: ((640, 400), (640, 380), (750, 380)),
            connections[3].id: ((250, 200), (480, 200)),
            connections[4].id: ((690, 200), (690, 320), (750, 320)),
        },
    )


def build_crossing(base: int, _rng: random.Random) -> DiagramGraph:
    """Two process routes cross visually without a junction."""
    in_a, v_a, out_a = f"IN-{base}", f"V-{base + 1}", f"OUT-{base + 2}"
    in_b, p_b, out_b = f"IN-{base + 10}", f"P-{base + 11}", f"OUT-{base + 12}"
    components = (
        _terminal(in_a, outlet=False),
        _vessel(v_a, measurement=False),
        _terminal(out_a, outlet=True),
        _terminal(in_b, outlet=False),
        _pump(p_b),
        _terminal(out_b, outlet=True),
    )
    connections = (
        _pipe(1, _port_endpoint(_id(in_a), "out"), _port_endpoint(_id(v_a), "in"), "route A"),
        _pipe(2, _port_endpoint(_id(v_a), "out"), _port_endpoint(_id(out_a), "in"), "route A"),
        _pipe(3, _port_endpoint(_id(in_b), "out"), _port_endpoint(_id(p_b), "suction"), "route B"),
        _pipe(
            4,
            _port_endpoint(_id(p_b), "discharge"),
            _port_endpoint(_id(out_b), "in"),
            "route B",
        ),
    )
    crossing_id = f"X-{base + 20}"
    return _finish(
        pattern=PatternId.CROSSING,
        base=base,
        components=components,
        junctions=(),
        connections=connections,
        hints={
            _id(in_a): (110, 245),
            _id(v_a): (350, 245),
            _id(out_a): (760, 245),
            _id(in_b): (110, 500),
            _id(p_b): (350, 500),
            _id(out_b): (960, 500),
        },
        assumptions=(
            "A small X marks a non-connected visual crossing.",
            "No process relationship exists between route A and route B.",
        ),
        waypoints={connections[3].id: ((600, 500), (600, 150), (960, 150), (960, 500))},
        crossing_ids=(crossing_id,),
    )


def build_multi_stage(base: int, _rng: random.Random) -> DiagramGraph:
    """A longer synthetic route: vessel, pump, vessel, exchanger, outlet."""
    tags = (
        f"IN-{base}",
        f"V-{base + 1}",
        f"P-{base + 2}",
        f"V-{base + 3}",
        f"E-{base + 4}",
        f"OUT-{base + 5}",
    )
    inlet, first_vessel, pump, second_vessel, exchanger, outlet = tags
    components = (
        _terminal(inlet, outlet=False),
        _vessel(first_vessel),
        _pump(pump),
        _vessel(second_vessel, measurement=False),
        _exchanger(exchanger),
        _terminal(outlet, outlet=True),
    )
    connections = (
        _pipe(1, _port_endpoint(_id(inlet), "out"), _port_endpoint(_id(first_vessel), "in")),
        _pipe(2, _port_endpoint(_id(first_vessel), "out"), _port_endpoint(_id(pump), "suction")),
        _pipe(3, _port_endpoint(_id(pump), "discharge"), _port_endpoint(_id(second_vessel), "in")),
        _pipe(4, _port_endpoint(_id(second_vessel), "out"), _port_endpoint(_id(exchanger), "in")),
        _pipe(5, _port_endpoint(_id(exchanger), "out"), _port_endpoint(_id(outlet), "in")),
    )
    return _finish(
        pattern=PatternId.MULTI_STAGE,
        base=base,
        components=components,
        junctions=(),
        connections=connections,
        hints={
            _id(inlet): (80, 350),
            _id(first_vessel): (245, 350),
            _id(pump): (420, 350),
            _id(second_vessel): (590, 350),
            _id(exchanger): (760, 350),
            _id(outlet): (960, 350),
        },
        assumptions=(
            "Synthetic multi-stage route for connectivity reasoning; not a process design.",
            "The exchanger is the single simplified circuit defined by educational_synthetic_v1.",
            "No operating state, duty, sizing, or actual flow is implied.",
        ),
    )


def build_parallel_equipment(base: int, _rng: random.Random) -> DiagramGraph:
    """Split and merge around a two-stage exchanger branch and a pump branch."""
    inlet, split, exchanger, vessel, pump, merge, outlet = (
        f"IN-{base}",
        f"J-{base + 1}",
        f"E-{base + 2}",
        f"V-{base + 3}",
        f"P-{base + 4}",
        f"J-{base + 5}",
        f"OUT-{base + 6}",
    )
    components = (
        _terminal(inlet, outlet=False),
        _exchanger(exchanger),
        _vessel(vessel, measurement=False),
        _pump(pump),
        _terminal(outlet, outlet=True),
    )
    junctions = (
        Junction(id=_id(split), tag=split, kind="tee"),
        Junction(id=_id(merge), tag=merge, kind="merge"),
    )
    connections = (
        _pipe(1, _port_endpoint(_id(inlet), "out"), _junction_endpoint(_id(split))),
        _pipe(
            2, _junction_endpoint(_id(split)), _port_endpoint(_id(exchanger), "in"), "upper branch"
        ),
        _pipe(
            3,
            _port_endpoint(_id(exchanger), "out"),
            _port_endpoint(_id(vessel), "in"),
            "upper branch",
        ),
        _pipe(
            4, _port_endpoint(_id(vessel), "out"), _junction_endpoint(_id(merge)), "upper branch"
        ),
        _pipe(
            5, _junction_endpoint(_id(split)), _port_endpoint(_id(pump), "suction"), "lower branch"
        ),
        _pipe(
            6,
            _port_endpoint(_id(pump), "discharge"),
            _junction_endpoint(_id(merge)),
            "lower branch",
        ),
        _pipe(7, _junction_endpoint(_id(merge)), _port_endpoint(_id(outlet), "in")),
    )
    return _finish(
        pattern=PatternId.PARALLEL_EQUIPMENT,
        base=base,
        components=components,
        junctions=junctions,
        connections=connections,
        hints={
            _id(inlet): (90, 350),
            _id(split): (240, 350),
            _id(exchanger): (470, 230),
            _id(vessel): (660, 230),
            _id(pump): (500, 485),
            _id(merge): (870, 350),
            _id(outlet): (1070, 350),
        },
        assumptions=(
            "Two depicted equipment branches share explicit split and merge junctions; one contains a simplified exchanger followed by a vessel, the other a pump.",
            "No flow split, balancing, pump duty, or valve operating state is implied.",
        ),
        waypoints={
            connections[1].id: ((240, 230), (425, 230)),
            connections[2].id: ((515, 230), (620, 230)),
            connections[3].id: ((755, 230), (870, 230), (870, 350)),
            connections[4].id: ((240, 485), (455, 485)),
            connections[5].id: ((545, 485), (870, 485), (870, 350)),
        },
    )


BUILDERS: dict[PatternId, Builder] = {
    PatternId.TRANSFER: build_transfer,
    PatternId.SPLIT_MERGE: build_split_merge,
    PatternId.BYPASS: build_bypass,
    PatternId.MEASUREMENT_CONTROL: build_measurement_control,
    PatternId.EXCHANGER_BYPASS: build_exchanger_bypass,
    PatternId.CROSSING: build_crossing,
    PatternId.MULTI_STAGE: build_multi_stage,
    PatternId.PARALLEL_EQUIPMENT: build_parallel_equipment,
}

LEGACY_PATTERNS: tuple[PatternId, ...] = (
    PatternId.TRANSFER,
    PatternId.SPLIT_MERGE,
    PatternId.BYPASS,
    PatternId.MEASUREMENT_CONTROL,
    PatternId.EXCHANGER_BYPASS,
    PatternId.CROSSING,
)
EXPANDED_PATTERNS: tuple[PatternId, ...] = (
    *LEGACY_PATTERNS,
    PatternId.MULTI_STAGE,
    PatternId.PARALLEL_EQUIPMENT,
)

PATTERN_ASSUMPTIONS: dict[PatternId, tuple[str, ...]] = {
    pattern: builder(101, random.Random(0)).assumptions for pattern, builder in BUILDERS.items()
}
