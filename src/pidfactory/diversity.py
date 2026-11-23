"""Rigorous, tag-invariant topology classification for typed P&ID graphs.

Two counts are reported and must not be confused:

``tag_distinct_graph_count``
    Number of distinct semantic graph hashes (tags, IDs and layout included).

``topology_distinct_graph_count``
    Number of exact typed-isomorphism classes. Component/junction IDs, tags,
    edge IDs, layout hints, coordinates and free-text service captions are
    ignored. Component types, component port interfaces, junction kinds, edge
    kinds, port roles/mediums, connection direction and parallel-edge
    multiplicities are preserved.

NetworkX ``MultiDiGraph`` passes ``edge_match`` a mapping of the form
``{edge_key: attribute_dict}``. A matcher that calls ``first.get("kind")`` on
that mapping silently compares ``None`` to ``None`` and therefore treats every
edge as equivalent. ``multi_edge_match`` below compares multisets of complete
attribute tuples instead, which is both correct for parallel edges and
invariant to edge insertion order.

Weisfeiler-Lehman hashing is used **only** as a prefilter. Its projection uses
an insertion-order-invariant multiset of parallel-edge kinds on each pair, so
isomorphic inputs always share a bucket; hash collisions can only add extra
exact checks, never a false distinction.

Scope decision: component *type* (e.g. valve vs control valve) and junction
*kind* are structural and included. Free-text ``service`` strings such as
"main route" are human captions, not topology, and excluded; bypass structure
is already represented by the junction/edge topology.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from typing import Any

import networkx as nx

from pidfactory.domain.schema import DiagramGraph

_EDGE_FIELDS: tuple[str, ...] = (
    "kind",
    "source_role",
    "target_role",
    "source_medium",
    "target_medium",
    "design_direction",
)


def _endpoint_semantics(graph: DiagramGraph, endpoint: Any) -> tuple[str, str]:
    """Return a semantic (role, medium) pair, never a raw node or port ID."""
    if endpoint.kind == "junction":
        junction = graph.junction_map().get(endpoint.id)
        return ("junction", junction.medium.value if junction is not None else "unknown")
    port = graph.port_map().get(endpoint.id)
    if port is None:
        return ("unknown", "unknown")
    return (port.role.value, port.medium.value)


def typed_graph(graph: DiagramGraph) -> nx.MultiDiGraph:
    """Project a graph onto its structural, tag-free, ID-free types."""
    result = nx.MultiDiGraph()
    for component in graph.components:
        result.add_node(
            component.id,
            typ=component.type.value,
            kind="component",
            junction_kind="",
            ports=tuple(sorted((port.role.value, port.medium.value) for port in component.ports)),
        )
    for junction in graph.junctions:
        result.add_node(
            junction.id,
            typ="junction",
            kind="junction",
            junction_kind=junction.kind,
            ports=(),
        )
    for connection in graph.connections:
        source_role, source_medium = _endpoint_semantics(graph, connection.source)
        target_role, target_medium = _endpoint_semantics(graph, connection.target)
        result.add_edge(
            graph.endpoint_owner_id(connection.source),
            graph.endpoint_owner_id(connection.target),
            kind=connection.kind.value,
            source_role=source_role,
            target_role=target_role,
            source_medium=source_medium,
            target_medium=target_medium,
            design_direction=bool(connection.design_direction),
        )
    return result


def _node_match(first: Mapping[str, Any], second: Mapping[str, Any]) -> bool:
    return (
        first.get("typ") == second.get("typ")
        and first.get("kind") == second.get("kind")
        and first.get("junction_kind") == second.get("junction_kind")
        and first.get("ports") == second.get("ports")
    )


def _attribute_multiset(edge_map: Mapping[Any, Mapping[str, Any]]) -> Counter[tuple[Any, ...]]:
    """Count complete edge signatures from NetworkX's nested edge mapping."""
    return Counter(
        tuple(attributes.get(field) for field in _EDGE_FIELDS) for attributes in edge_map.values()
    )


def multi_edge_match(
    first: Mapping[Any, Mapping[str, Any]], second: Mapping[Any, Mapping[str, Any]]
) -> bool:
    """Compare parallel directed edges by their full typed attribute multiset."""
    return _attribute_multiset(first) == _attribute_multiset(second)


def _wl_signature(projected: nx.MultiDiGraph) -> str:
    """Invariant WL prefilter bucket; never the final equality decision."""
    simple = nx.Graph()
    for node, data in projected.nodes(data=True):
        simple.add_node(
            node,
            typ=data.get("typ"),
            kind=data.get("kind"),
            junction_kind=data.get("junction_kind"),
            ports=data.get("ports"),
        )
    parallel_kinds: dict[tuple[str, str], list[str]] = defaultdict(list)
    for source, target, data in projected.edges(data=True):
        parallel_kinds[(source, target)].append(str(data.get("kind")))
    for (source, target), kinds in parallel_kinds.items():
        simple.add_edge(source, target, kinds=tuple(sorted(kinds)))
    try:
        return str(
            nx.weisfeiler_lehman_graph_hash(
                simple,
                node_attr="typ",
                edge_attr="kinds",
                iterations=4,
            )
        )
    except (AttributeError, TypeError, ValueError):  # pragma: no cover - version dependent
        return "wl-unavailable"


def topology_classes(graphs: Sequence[DiagramGraph]) -> list[list[int]]:
    """Group indices of exactly typed-isomorphic graphs, deterministically."""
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
                edge_match=multi_edge_match,
            ):
                classes[class_index].append(index)
                placed = True
                break
        if not placed:
            representatives.append(index)
            classes.append([index])
    return classes


def diversity_summary(
    graphs: Sequence[DiagramGraph],
    *,
    graph_hashes: Sequence[str],
    representative_ids: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Compute both diversity counts plus per-class membership evidence."""
    if len(graphs) != len(graph_hashes):
        raise ValueError("graphs and graph_hashes must have equal length")
    if representative_ids is not None and len(representative_ids) != len(graphs):
        raise ValueError("representative_ids must have the same length as graphs")
    classes = topology_classes(graphs)
    sizes = sorted((len(group) for group in classes), reverse=True)
    signatures: dict[tuple[int, int, int], list[int]] = defaultdict(list)
    for index, graph in enumerate(graphs):
        signatures[(len(graph.components), len(graph.junctions), len(graph.connections))].append(
            index
        )
    hard_negatives: list[dict[str, Any]] = []
    for signature, indices in sorted(signatures.items()):
        for position, first in enumerate(indices):
            for second in indices[position + 1 :]:
                if any(first in group and second in group for group in classes):
                    continue
                hard_negatives.append(
                    {
                        "first": representative_ids[first] if representative_ids else str(first),
                        "second": representative_ids[second] if representative_ids else str(second),
                        "signature": list(signature),
                    }
                )
    details = []
    for group in classes:
        member_ids = (
            [representative_ids[index] for index in group]
            if representative_ids
            else [str(index) for index in group]
        )
        details.append(
            {
                "representative_id": member_ids[0],
                "member_ids": member_ids,
                "size": len(group),
            }
        )
    return {
        "tag_distinct_graph_count": len(set(graph_hashes)),
        "topology_distinct_graph_count": len(classes),
        "topology_class_sizes": sizes,
        "topology_classes": details,
        "hard_negative_pairs": len(hard_negatives),
        "hard_negative_examples": hard_negatives[:12],
        "tag_distinct_is_topology_distinct": len(set(graph_hashes)) == len(classes),
        "method": (
            "invariant WL-4 prefilter + exact NetworkX typed MultiDiGraph isomorphism "
            "with parallel-edge attribute multiset matching"
        ),
    }


__all__ = [
    "diversity_summary",
    "multi_edge_match",
    "topology_classes",
    "typed_graph",
]
