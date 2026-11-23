"""Topology-aware diversity analysis.

Tag renaming is not structural diversity. This module makes that distinction
explicit by reporting two independent counts:

``tag_distinct_graph_count``
    Number of distinct semantic graph hashes (tags and IDs included).

``topology_distinct_graph_count``
    Number of exact typed-isomorphism classes. Tags, IDs, layout hints and
    question text are ignored; component types, junction presence, connection
    kinds and port roles/mediums are preserved. A Weisfeiler-Lehman hash is used
    only to accelerate grouping; every candidate match is confirmed with
    NetworkX typed graph isomorphism, so hash collisions cannot inflate the
    reported count.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import networkx as nx

from pidfactory.domain.schema import DiagramGraph


def typed_graph(graph: DiagramGraph) -> nx.MultiDiGraph:
    """Project a graph onto its structural, tag-free types."""
    result = nx.MultiDiGraph()
    for component in graph.components:
        result.add_node(component.id, typ=component.type.value, kind="component")
    for junction in graph.junctions:
        result.add_node(junction.id, typ="junction", kind="junction")
    for connection in graph.connections:
        source = graph.endpoint_owner_id(connection.source)
        target = graph.endpoint_owner_id(connection.target)
        source_port = graph.port_map().get(connection.source.id)
        target_port = graph.port_map().get(connection.target.id)
        result.add_edge(
            source,
            target,
            kind=connection.kind.value,
            source_role=source_port.role.value if source_port is not None else source,
            target_role=target_port.role.value if target_port is not None else target,
            source_medium=source_port.medium.value if source_port is not None else "junction",
            target_medium=target_port.medium.value if target_port is not None else "junction",
        )
    return result


def _node_match(first: dict[str, Any], second: dict[str, Any]) -> bool:
    return first.get("typ") == second.get("typ") and first.get("kind") == second.get("kind")


def _edge_match(first: dict[str, Any], second: dict[str, Any]) -> bool:
    keys = ("kind", "source_role", "target_role", "source_medium", "target_medium")
    return all(first.get(key) == second.get(key) for key in keys)


def _wl_signature(projected: nx.MultiDiGraph) -> str:
    """Coarse deterministic bucket; never used as final proof of isomorphism."""
    # WL in NetworkX does not support multigraphs; use a simple undirected
    # projection purely as a bucketing hint. Exact confirmation still runs on
    # the full directed MultiDiGraph below.
    simple = nx.Graph()
    for node, data in projected.nodes(data=True):
        simple.add_node(node, type=data.get("typ"))
    for source, target, data in projected.edges(data=True):
        simple.add_edge(source, target, kind=data.get("kind"))
    try:
        return str(
            nx.weisfeiler_lehman_graph_hash(
                simple, node_attr="type", edge_attr="kind", iterations=4
            )
        )
    except (AttributeError, TypeError, ValueError):  # pragma: no cover - version dependent
        return "wl-unavailable"


def topology_classes(graphs: Sequence[DiagramGraph]) -> list[list[int]]:
    """Return groups of indices whose graphs are exactly typed-isomorphic.

    Ordering is deterministic: inputs are processed in the given order and each
    class keeps its first-seen representative.
    """
    projections = [typed_graph(graph) for graph in graphs]
    signatures = [_wl_signature(projection) for projection in projections]
    classes: list[list[int]] = []
    representatives: list[int] = []
    for index, projection in enumerate(projections):
        placed = False
        for class_index, representative in enumerate(representatives):
            if signatures[index] != signatures[representative]:
                continue
            if nx.is_isomorphic(
                projections[representative],
                projection,
                node_match=_node_match,
                edge_match=_edge_match,
            ):
                classes[class_index].append(index)
                placed = True
                break
        if not placed:
            representatives.append(index)
            classes.append([index])
    return classes


def diversity_summary(
    graphs: Sequence[DiagramGraph], *, graph_hashes: Sequence[str]
) -> dict[str, Any]:
    """Compute both diversity counts and the class-size distribution."""
    if len(graphs) != len(graph_hashes):
        raise ValueError("graphs and graph_hashes must have equal length")
    classes = topology_classes(graphs)
    sizes = sorted((len(group) for group in classes), reverse=True)
    return {
        "tag_distinct_graph_count": len(set(graph_hashes)),
        "topology_distinct_graph_count": len(classes),
        "topology_class_sizes": sizes,
        "tag_distinct_is_topology_distinct": len(set(graph_hashes)) == len(classes),
        "method": "WL-4 bucketing + NetworkX typed MultiDiGraph isomorphism confirmation",
    }


__all__ = ["diversity_summary", "topology_classes", "typed_graph"]
