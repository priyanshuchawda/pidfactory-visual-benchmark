"""Model-facing render output must not expose generator pattern metadata."""

from __future__ import annotations

from xml.etree import ElementTree

from tests.conftest import RenderedCase

from pidfactory.config import GeneratorConfig
from pidfactory.domain.schema import PatternId
from pidfactory.pipeline import render_graph


def _visible_svg_text(svg: str) -> str:
    root = ElementTree.fromstring(svg)
    return " ".join(
        "".join(element.itertext()).strip()
        for element in root.iter()
        if element.tag.endswith("text")
    )


def test_benchmark_clean_hides_pattern_metadata(
    make_rendered_case,
) -> None:
    case: RenderedCase = make_rendered_case(PatternId.TRANSFER, 42, 0)
    config = GeneratorConfig(seed=42, count=1, output_dir="")
    clean_text = _visible_svg_text(case.artifacts.svg_text).lower()
    assert "transfer" not in clean_text
    assert "pattern=" not in clean_text
    assert "profile=" not in clean_text

    audit = render_graph(
        case.graph,
        svg_width=config.svg_width,
        svg_height=config.svg_height,
        font_size=config.font_size,
        png_width=config.image_width,
        png_height=config.image_height,
        profile="audit_preview",
    )
    assert "pattern=transfer" in _visible_svg_text(audit.svg_text).lower()
