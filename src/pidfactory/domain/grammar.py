"""Bounded, coverage-driven pattern composition and typed rewrites."""

from __future__ import annotations

from pidfactory.domain.patterns import BUILDERS, EXPANDED_PATTERNS, LEGACY_PATTERNS
from pidfactory.domain.rewrites import (
    EXPANDED_OPERATORS,
    LEGACY_OPERATORS,
    RULE_PROFILE,
    ComposedGraph,
    apply_rewrites,
)
from pidfactory.domain.schema import DiagramGraph, PatternId
from pidfactory.domain.seeding import stage_rng


def choose_pattern(patterns: tuple[PatternId, ...], seed: int, attempt_index: int) -> PatternId:
    """Select a pattern with deterministic round-robin coverage."""
    ordered = tuple(sorted(patterns, key=lambda item: item.value))
    return ordered[(seed + attempt_index) % len(ordered)]


def choose_rewrite_steps(seed: int, attempt_index: int, minimum: int, maximum: int) -> int:
    """Choose a bounded rewrite depth from an isolated deterministic stream."""
    if maximum < minimum or minimum < 0:
        raise ValueError("invalid rewrite step bounds")
    if minimum == maximum:
        return minimum
    return stage_rng(seed, attempt_index, "rewrite_steps").randint(minimum, maximum)


def compose_graph_detailed(
    pattern: PatternId,
    *,
    seed: int,
    attempt_index: int,
    rewrite_steps: int = 0,
    max_components: int = 16,
    operators: tuple[str, ...] = LEGACY_OPERATORS,
    grammar_profile: str = "legacy_v1",
) -> ComposedGraph:
    """Build one semantic graph with its complete rewrite history."""
    allowed_patterns = LEGACY_PATTERNS if grammar_profile == "legacy_v1" else EXPANDED_PATTERNS
    allowed_operators = LEGACY_OPERATORS if grammar_profile == "legacy_v1" else EXPANDED_OPERATORS
    if grammar_profile not in {"legacy_v1", "expanded_v2"}:
        raise ValueError(f"unknown grammar profile: {grammar_profile}")
    if pattern not in allowed_patterns:
        raise ValueError(f"pattern {pattern.value} requires grammar_profile='expanded_v2'")
    if any(operator not in allowed_operators for operator in operators):
        raise ValueError(f"rewrite operator requires grammar_profile='expanded_v2': {operators}")
    rng = stage_rng(seed, attempt_index, f"graph:{pattern.value}")
    # Nonsequential base numbers avoid a text-only shortcut from regular
    # tag-number arithmetic across images while keeping replay deterministic.
    base = BUILDERS[pattern](101 + rng.randrange(0, 9000), rng).with_computed_occupancy()
    base = base.model_copy(
        update={"metadata": {**base.metadata, "grammar_profile": grammar_profile}}
    )
    if rewrite_steps <= 0:
        unchanged = base.model_copy(
            update={
                "metadata": {
                    **base.metadata,
                    "rewrite_history": [],
                    "rewrite_rejected_attempts": [],
                    "rule_profile": RULE_PROFILE,
                }
            }
        )
        return ComposedGraph(graph=unchanged, rewrite_history=(), rejected_attempts=())
    composed = apply_rewrites(
        base,
        seed=seed,
        attempt_index=attempt_index,
        steps=rewrite_steps,
        max_components=max_components,
        operators=operators,
    )
    expanded_graph = composed.graph.model_copy(
        update={"metadata": {**composed.graph.metadata, "grammar_profile": grammar_profile}}
    )
    return ComposedGraph(
        graph=expanded_graph,
        rewrite_history=composed.rewrite_history,
        rejected_attempts=composed.rejected_attempts,
    )


def compose_graph(
    pattern: PatternId,
    *,
    seed: int,
    attempt_index: int,
    rewrite_steps: int = 0,
    max_components: int = 16,
    operators: tuple[str, ...] = LEGACY_OPERATORS,
    grammar_profile: str = "legacy_v1",
) -> DiagramGraph:
    """Build one semantic graph from an approved pattern and stage RNG.

    The default keeps the original six fixed motifs for backward compatibility.
    Generation passes a bounded rewrite depth to exercise the typed grammar.
    """
    return compose_graph_detailed(
        pattern,
        seed=seed,
        attempt_index=attempt_index,
        rewrite_steps=rewrite_steps,
        max_components=max_components,
        operators=operators,
        grammar_profile=grammar_profile,
    ).graph


__all__ = [
    "choose_pattern",
    "choose_rewrite_steps",
    "compose_graph",
    "compose_graph_detailed",
]
