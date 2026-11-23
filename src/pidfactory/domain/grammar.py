"""Bounded, coverage-driven pattern composition."""

from __future__ import annotations

from pidfactory.domain.patterns import BUILDERS
from pidfactory.domain.schema import DiagramGraph, PatternId
from pidfactory.domain.seeding import stage_rng


def choose_pattern(patterns: tuple[PatternId, ...], seed: int, attempt_index: int) -> PatternId:
    """Select a pattern with deterministic round-robin coverage."""
    ordered = tuple(sorted(patterns, key=lambda item: item.value))
    return ordered[(seed + attempt_index) % len(ordered)]


def compose_graph(
    pattern: PatternId,
    *,
    seed: int,
    attempt_index: int,
) -> DiagramGraph:
    """Build one semantic graph from an approved pattern and stage RNG."""
    rng = stage_rng(seed, attempt_index, f"graph:{pattern.value}")
    base = 101 + rng.randrange(0, 90) * 10
    return BUILDERS[pattern](base, rng)
