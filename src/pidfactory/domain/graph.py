"""NetworkX adapters and executable graph queries.

All path queries operate on the process-pipe projection unless explicitly stated.
Signal and measurement edges can never create process reachability.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Iterable

import networkx as nx

from pidfactory.canonical import canonical_hash
from pidfactory.domain.schema import ComponentType, DiagramGraph, EdgeKind


def build_multigraph(graph: DiagramGraph) -> nx.MultiDiGraph:
    """Build a directed multigraph with connections as stable edge keys."""
    result = nx.MultiDiGraph()
    for component in graph.components:
        result.add_node(
            component.id,
            label=component.tag,
            node_type=component.type.value,
            is_junction=False,
        )
    for junction in graph.junctions:
        result.add_node(
            junction.id,
            label=junction.tag,
            node_type=junction.kind,
            is_junction=True,
        )
    for connection in graph.connections:
        result.add_edge(
            graph.endpoint_owner_id(connection.source),
            graph.endpoint_owner_id(connection.target),
            key=connection.id,
            kind=connection.kind.value,
            service=connection.service,
            design_direction=connection.design_direction,
        )
    return result


def process_projection(graph: DiagramGraph) -> nx.DiGraph:
    """Return a simple directed graph containing process-pipe edges only."""
    projection = nx.DiGraph()
    projection.add_nodes_from(build_multigraph(graph).nodes)
    for connection in graph.connections:
        if connection.kind is not EdgeKind.PROCESS_PIPE:
            continue
        projection.add_edge(
            graph.endpoint_owner_id(connection.source),
            graph.endpoint_owner_id(connection.target),
            connection_id=connection.id,
        )
    return projection


def process_neighbors(graph: DiagramGraph, node_id: str) -> set[str]:
    """Return immediate downstream process neighbors of *node_id*."""
    projection = process_projection(graph)
    if node_id not in projection:
        return set()
    return set(projection.successors(node_id))


def process_predecessors(graph: DiagramGraph, node_id: str) -> set[str]:
    """Return immediate upstream process neighbors of *node_id*."""
    projection = process_projection(graph)
    if node_id not in projection:
        return set()
    return set(projection.predecessors(node_id))


def _allowed(node: str, avoid: frozenset[str]) -> bool:
    return node not in avoid


def reachable(
    graph: DiagramGraph,
    source_id: str,
    target_id: str,
    *,
    avoid: Iterable[str] = (),
) -> bool:
    """Return whether a process-pipe route exists from source to target.

    ``avoid`` removes nodes from the route. This is structural reachability under
    the declared design direction; it is not a claim about operating flow.
    """
    if source_id == target_id:
        return _allowed(source_id, frozenset(avoid))
    blocked = frozenset(avoid)
    projection = process_projection(graph)
    if source_id not in projection or target_id not in projection:
        return False
    seen = {source_id}
    queue = deque([source_id])
    while queue:
        current = queue.popleft()
        for neighbor in projection.successors(current):
            if neighbor in seen or not _allowed(neighbor, blocked):
                continue
            if neighbor == target_id:
                return True
            seen.add(neighbor)
            queue.append(neighbor)
    return False


def find_process_path(
    graph: DiagramGraph,
    source_id: str,
    target_id: str,
    *,
    avoid: Iterable[str] = (),
) -> tuple[list[str], list[str]] | None:
    """Return one process route as ``(node_ids, connection_ids)`` or ``None``."""
    blocked = frozenset(avoid)
    if source_id == target_id:
        return ([source_id], []) if _allowed(source_id, blocked) else None
    projection = process_projection(graph)
    if source_id not in projection or target_id not in projection:
        return None
    queue: deque[str] = deque([source_id])
    previous: dict[str, tuple[str, str]] = {}
    seen = {source_id}
    while queue:
        current = queue.popleft()
        for neighbor, attrs in projection[current].items():
            connection_id = str(attrs["connection_id"])
            if neighbor in seen or not _allowed(neighbor, blocked):
                continue
            previous[neighbor] = (current, connection_id)
            if neighbor == target_id:
                nodes = [target_id]
                edges: list[str] = []
                cursor = target_id
                while cursor != source_id:
                    before, edge_id = previous[cursor]
                    nodes.append(before)
                    edges.append(edge_id)
                    cursor = before
                nodes.reverse()
                edges.reverse()
                return nodes, edges
            seen.add(neighbor)
            queue.append(neighbor)
    return None


def enumerate_process_paths(
    graph: DiagramGraph,
    source_id: str,
    target_id: str,
    *,
    avoid: Iterable[str] = (),
    max_paths: int = 64,
) -> list[tuple[list[str], list[str]]]:
    """Independently enumerate bounded simple paths for oracle cross-checks."""
    blocked = frozenset(avoid)
    if source_id == target_id:
        return [([source_id], [])] if _allowed(source_id, blocked) else []
    adjacency: dict[str, list[tuple[str, str]]] = {}
    for connection in graph.connections:
        if connection.kind is not EdgeKind.PROCESS_PIPE:
            continue
        source = graph.endpoint_owner_id(connection.source)
        target = graph.endpoint_owner_id(connection.target)
        adjacency.setdefault(source, []).append((target, connection.id))
    results: list[tuple[list[str], list[str]]] = []
    stack: list[tuple[str, list[str], list[str], frozenset[str]]] = [
        (source_id, [source_id], [], frozenset({source_id}))
    ]
    while stack and len(results) < max_paths:
        current, nodes, edges, visited = stack.pop()
        for neighbor, connection_id in adjacency.get(current, []):
            if neighbor == target_id:
                results.append(([*nodes, neighbor], [*edges, connection_id]))
                if len(results) >= max_paths:
                    break
            elif neighbor not in visited and _allowed(neighbor, blocked):
                stack.append(
                    (
                        neighbor,
                        [*nodes, neighbor],
                        [*edges, connection_id],
                        visited | {neighbor},
                    )
                )
    return sorted(results)


def reachable_by_enumeration(
    graph: DiagramGraph,
    source_id: str,
    target_id: str,
    *,
    avoid: Iterable[str] = (),
) -> bool:
    """Second, implementation-independent reachability check."""
    return bool(enumerate_process_paths(graph, source_id, target_id, avoid=avoid, max_paths=1))


def direct_connection(graph: DiagramGraph, node_a: str, node_b: str) -> list[str]:
    """Return process-pipe connection IDs directly joining two nodes."""
    return [
        connection.id
        for connection in graph.connections
        if connection.kind is EdgeKind.PROCESS_PIPE
        and {graph.endpoint_owner_id(connection.source), graph.endpoint_owner_id(connection.target)}
        == {node_a, node_b}
    ]


def outgoing_process_degree(graph: DiagramGraph, node_id: str) -> int:
    """Return the number of outgoing process connections from a node."""
    return sum(
        1
        for connection in graph.connections
        if connection.kind is EdgeKind.PROCESS_PIPE
        and graph.endpoint_owner_id(connection.source) == node_id
    )


def count_components(graph: DiagramGraph, component_type: ComponentType) -> int:
    """Count graph components of a given type."""
    return sum(1 for component in graph.components if component.type is component_type)


def semantic_graph_hash(graph: DiagramGraph) -> str:
    """Stable hash of the semantic graph, excluding layout and run provenance."""
    return canonical_hash(graph.canonical_dict())
