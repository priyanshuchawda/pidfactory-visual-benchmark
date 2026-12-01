"""Bounded compositional process-network construction for diagnostic tasks.

The composition tree is a structural educational schematic, not a process
simulation. Serial nodes concatenate directed subnetworks; parallel nodes add a
typed tee/merge pair and alternatives between them.
"""

from __future__ import annotations

import random
from collections.abc import Callable
from dataclasses import dataclass
from itertools import pairwise

from pidfactory.domain.patterns import (
    _exchanger,
    _finish,
    _pipe,
    _pump,
    _valve,
    _vessel,
)
from pidfactory.domain.schema import (
    Component,
    ComponentType,
    Connection,
    DiagramGraph,
    Endpoint,
    Junction,
    PatternId,
)


@dataclass(frozen=True)
class Equipment:
    """One supported two-port process component in a composition tree."""

    key: str
    component_type: ComponentType
    role: str = ""

    def __post_init__(self) -> None:
        if self.component_type not in {
            ComponentType.VESSEL,
            ComponentType.PUMP,
            ComponentType.VALVE,
            ComponentType.EXCHANGER,
        }:
            raise ValueError(f"unsupported compositional equipment: {self.component_type.value}")
        if not self.key:
            raise ValueError("equipment key must not be empty")


@dataclass(frozen=True)
class Serial:
    """Concatenate two or more directed subnetworks in order."""

    parts: tuple[Network, ...]

    def __post_init__(self) -> None:
        if len(self.parts) < 2:
            raise ValueError("serial composition requires at least two parts")


@dataclass(frozen=True)
class Parallel:
    """Join two or three directed alternatives between a tee and merge."""

    branches: tuple[Network, ...]

    def __post_init__(self) -> None:
        if not 2 <= len(self.branches) <= 3:
            raise ValueError("parallel composition supports two or three branches")


type Network = Equipment | Serial | Parallel


def composition_depth(network: Network) -> int:
    """Return maximum nested parallel depth; serial nodes add no depth."""
    if isinstance(network, Equipment):
        return 0
    if isinstance(network, Serial):
        return max(composition_depth(part) for part in network.parts)
    return 1 + max(composition_depth(branch) for branch in network.branches)


def directed_route_count(network: Network) -> int:
    """Return exact route count for a bounded acyclic composition tree."""
    if isinstance(network, Equipment):
        return 1
    if isinstance(network, Serial):
        count = 1
        for part in network.parts:
            count *= directed_route_count(part)
        return count
    return sum(directed_route_count(branch) for branch in network.branches)


def nested_diagnostic_tree() -> Network:
    """Return the reusable two-level, three-route diagnostic composition."""
    feed = Equipment("shared_feed", ComponentType.VESSEL, "shared upstream equipment")
    required = Equipment("required_exchanger", ComponentType.EXCHANGER, "required route component")
    branch_exclusion = Equipment(
        "branch_exclusion", ComponentType.VALVE, "branch-specific exclusion"
    )
    shared_exclusion = Equipment("shared_exclusion", ComponentType.VALVE, "shared exclusion target")
    nested = Parallel(
        (
            Serial(
                (
                    Equipment("nested_a_pump", ComponentType.PUMP, "nested alternative A"),
                    Equipment("nested_a_vessel", ComponentType.VESSEL, "nested alternative A"),
                )
            ),
            Serial(
                (
                    branch_exclusion,
                    Equipment("nested_b_exchanger", ComponentType.EXCHANGER, "nested alternative B"),
                )
            ),
        )
    )
    alternatives = Parallel(
        (
            Serial(
                (
                    Equipment("outer_a_pump", ComponentType.PUMP, "outer alternative A"),
                    Equipment("outer_a_valve", ComponentType.VALVE, "outer alternative A"),
                )
            ),
            Serial((required, nested)),
        )
    )
    return Serial((feed, alternatives, shared_exclusion))


def _size(network: Network) -> tuple[float, float]:
    if isinstance(network, Equipment):
        return (190.0, 150.0)
    if isinstance(network, Serial):
        dimensions = [_size(part) for part in network.parts]
        return (
            sum(width for width, _ in dimensions) + 140.0 * (len(dimensions) - 1),
            max(height for _, height in dimensions),
        )
    dimensions = [_size(branch) for branch in network.branches]
    return (
        max(width for width, _ in dimensions) + 280.0,
        sum(height for _, height in dimensions) + 130.0 * (len(dimensions) - 1),
    )


def _validate_composition_bounds(network: Network) -> None:
    """Reject oversized composition trees before graph allocation or layout."""
    pending: list[tuple[Network, int]] = [(network, 0)]
    node_count = 0
    equipment_count = 0
    max_parallel_depth = 0
    while pending:
        node, parallel_depth = pending.pop()
        node_count += 1
        if node_count > 255:
            raise ValueError("composition exceeds the supported 255 tree-node bound")
        if isinstance(node, Equipment):
            equipment_count += 1
            if equipment_count + 2 > 40:
                raise ValueError("composition exceeds the supported 40-component bound")
        elif isinstance(node, Serial):
            pending.extend((part, parallel_depth) for part in node.parts)
        else:
            parallel_depth += 1
            max_parallel_depth = max(max_parallel_depth, parallel_depth)
            if max_parallel_depth > 8:
                raise ValueError("composition exceeds the supported parallel nesting depth of 8")
            pending.extend((branch, parallel_depth) for branch in node.branches)


class _Compiler:
    def __init__(self, base: int) -> None:
        self.base = base
        self.components: list[Component] = []
        self.junctions: list[Junction] = []
        self.connections: list[Connection] = []
        self.equipment: dict[str, Component] = {}
        self.parallel_junctions: dict[str, tuple[str, str]] = {}
        self._edge_index = 0
        self._junction_index = 0

    def _edge(self, source: Endpoint, target: Endpoint) -> None:
        self._edge_index += 1
        self.connections.append(_pipe(self._edge_index, source, target))

    def _equipment(self, node: Equipment) -> tuple[Endpoint, Endpoint]:
        if node.key in self.equipment:
            raise ValueError(f"duplicate composition equipment key: {node.key}")
        prefix = {
            ComponentType.VESSEL: "V",
            ComponentType.PUMP: "P",
            ComponentType.VALVE: "XV",
            ComponentType.EXCHANGER: "E",
        }[node.component_type]
        tag = f"{prefix}-{self.base + 100 + len(self.components)}"
        factories: dict[ComponentType, Callable[[], Component]] = {
            ComponentType.VESSEL: lambda: _vessel(tag, measurement=False),
            ComponentType.PUMP: lambda: _pump(tag),
            ComponentType.VALVE: lambda: _valve(tag),
            ComponentType.EXCHANGER: lambda: _exchanger(tag),
        }
        factory = factories[node.component_type]
        component = factory()
        if node.role:
            component = component.model_copy(update={"role": node.role})
        self.components.append(component)
        self.equipment[node.key] = component
        input_name, output_name = {
            ComponentType.PUMP: ("suction", "discharge"),
            ComponentType.VESSEL: ("in", "out"),
            ComponentType.VALVE: ("in", "out"),
            ComponentType.EXCHANGER: ("in", "out"),
        }[node.component_type]
        return (
            Endpoint(kind="port", id=f"{component.id}.{input_name}"),
            Endpoint(kind="port", id=f"{component.id}.{output_name}"),
        )

    def emit(self, network: Network, path: str = "root") -> tuple[Endpoint, Endpoint]:
        if isinstance(network, Equipment):
            return self._equipment(network)
        if isinstance(network, Serial):
            boundaries = [self.emit(part, f"{path}/s{index}") for index, part in enumerate(network.parts)]
            for (_, previous_out), (next_in, _) in pairwise(boundaries):
                self._edge(previous_out, next_in)
            return boundaries[0][0], boundaries[-1][1]

        self._junction_index += 1
        tee_id = f"JC{self._junction_index:03d}T"
        merge_id = f"JC{self._junction_index:03d}M"
        tee_tag = f"J-{self.base + 500 + self._junction_index * 2}"
        merge_tag = f"J-{self.base + 501 + self._junction_index * 2}"
        self.junctions.extend(
            (
                Junction(id=tee_id, tag=tee_tag, kind="tee"),
                Junction(id=merge_id, tag=merge_tag, kind="merge"),
            )
        )
        self.parallel_junctions[path] = (tee_id, merge_id)
        tee = Endpoint(kind="junction", id=tee_id)
        merge = Endpoint(kind="junction", id=merge_id)
        for index, branch in enumerate(network.branches):
            branch_in, branch_out = self.emit(branch, f"{path}/p{index}")
            self._edge(tee, branch_in)
            self._edge(branch_out, merge)
        return tee, merge

    def layout(
        self, network: Network, x: float, center_y: float, hints: dict[str, tuple[float, float]], path: str = "root"
    ) -> None:
        if isinstance(network, Equipment):
            component = self.equipment[network.key]
            hints[component.id] = (x + 95.0, center_y)
            return
        if isinstance(network, Serial):
            cursor = x
            for index, part in enumerate(network.parts):
                self.layout(part, cursor, center_y, hints, f"{path}/s{index}")
                cursor += _size(part)[0] + 140.0
            return

        tee_id, merge_id = self.parallel_junctions[path]
        branch_sizes = [_size(branch) for branch in network.branches]
        max_branch_width = max(width for width, _ in branch_sizes)
        hints[tee_id] = (x + 70.0, center_y)
        hints[merge_id] = (x + max_branch_width + 210.0, center_y)
        total_height = sum(height for _, height in branch_sizes) + 130.0 * (
            len(branch_sizes) - 1
        )
        cursor_y = center_y - total_height / 2.0
        for index, (branch, (_, height)) in enumerate(zip(network.branches, branch_sizes, strict=True)):
            branch_center = cursor_y + height / 2.0
            self.layout(branch, x + 140.0, branch_center, hints, f"{path}/p{index}")
            cursor_y += height + 130.0


def compile_process_network(network: Network, base: int, *, production: str) -> DiagramGraph:
    """Compile a bounded composition tree into the typed diagram graph model."""
    if not production:
        raise ValueError("composition production name must not be empty")
    _validate_composition_bounds(network)
    if directed_route_count(network) > 4096:
        raise ValueError("composition exceeds the supported 4096 directed-route bound")
    compiler = _Compiler(base)
    module_in, module_out = compiler.emit(network)
    inlet_tag = f"IN-{base}"
    outlet_tag = f"OUT-{base + 900}"
    # Use existing boundary builders so terminal ports keep the established schema.
    from pidfactory.domain.patterns import _terminal

    inlet = _terminal(inlet_tag, outlet=False)
    outlet = _terminal(outlet_tag, outlet=True)
    compiler._edge(Endpoint(kind="port", id=f"{inlet.id}.out"), module_in)
    compiler._edge(module_out, Endpoint(kind="port", id=f"{outlet.id}.in"))
    compiler.components[:0] = [inlet]
    compiler.components.append(outlet)

    root_width, _root_height = _size(network)
    center_y = 1000.0
    module_x = 260.0
    hints: dict[str, tuple[float, float]] = {
        inlet.id: (100.0, center_y),
        outlet.id: (module_x + root_width + 170.0, center_y),
    }
    compiler.layout(network, module_x, center_y, hints)
    components = tuple(compiler.components)
    if len(components) > 40:
        raise ValueError(f"composed network exceeds 40 components: {len(components)}")
    graph = _finish(
        pattern=PatternId.NESTED_NETWORK,
        base=base,
        components=components,
        junctions=tuple(compiler.junctions),
        connections=tuple(compiler.connections),
        hints=hints,
        assumptions=(
            "A typed serial/parallel composition for visual route reasoning.",
            "Branches are schematic alternatives; no process-flow balance or equipment state is implied.",
            "Process-pipe direction is the depicted design direction, not observed physical flow.",
        ),
    )
    component_roles = {key: compiler.equipment[key].id for key in compiler.equipment}
    return graph.model_copy(
        update={
            "metadata": {
                **graph.metadata,
                "composition_contract": {
                    "production": production,
                    "branch_nesting_depth": composition_depth(network),
                    "directed_route_count": directed_route_count(network),
                    "component_count": len(components),
                    "role_ids": component_roles,
                },
            }
        }
    ).with_computed_occupancy()


def build_nested_diagnostic_network(base: int, _rng: random.Random) -> DiagramGraph:
    """Build three alternatives with nested branching and shared equipment.

    One route bypasses the required exchanger. A second-level branch offers
    two routes after that exchanger. The tree is deliberately sized and laid
    out as one coherent network rather than selected from a fixed motif list.
    """
    network = nested_diagnostic_tree()
    if composition_depth(network) != 2 or directed_route_count(network) != 3:
        raise ValueError("nested diagnostic composition failed its declared structural contract")
    return compile_process_network(network, base, production="nested_serial_parallel_v1")
