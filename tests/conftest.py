"""Shared fixtures for fast, offline tests."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import pytest

from pidfactory.config import GeneratorConfig
from pidfactory.domain.grammar import compose_graph
from pidfactory.domain.schema import DiagramGraph, PatternId, QuestionFamily
from pidfactory.oracle import QuestionSpec, generate_question
from pidfactory.pipeline import RenderArtifacts, render_graph


@dataclass(frozen=True)
class RenderedCase:
    """A semantic graph, a valid question and its real rendered artifacts."""

    graph: DiagramGraph
    artifacts: RenderArtifacts
    spec: QuestionSpec


@pytest.fixture
def make_rendered_case() -> Callable[[PatternId, int, int], RenderedCase]:
    """Build a real rendered case for one pattern/seed/attempt combination."""

    def _make(pattern: PatternId, seed: int = 42, attempt: int = 0) -> RenderedCase:
        graph = compose_graph(pattern, seed=seed, attempt_index=attempt)
        spec = generate_question(
            graph,
            tuple(QuestionFamily),
            seed=seed,
            sample_index=attempt,
        )
        assert spec is not None
        config = GeneratorConfig(seed=seed, count=1, output_dir="")
        artifacts = render_graph(
            graph,
            svg_width=config.svg_width,
            svg_height=config.svg_height,
            font_size=config.font_size,
            png_width=config.image_width,
            png_height=config.image_height,
        )
        return RenderedCase(graph=graph, artifacts=artifacts, spec=spec)

    return _make
