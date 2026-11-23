"""Offline review-pack artifacts remain evidence, not human sign-off."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

from PIL import Image
from tests.conftest import RenderedCase

from pidfactory.config import GeneratorConfig
from pidfactory.domain.schema import PatternId
from pidfactory.reviewpack import build_review_pack


def test_review_pack_is_generated_with_pending_signoff(
    tmp_path: Path, make_rendered_case: Callable[..., RenderedCase]
) -> None:
    case = make_rendered_case(PatternId.TRANSFER)
    run = tmp_path / "run"
    (run / "diagrams").mkdir(parents=True)
    (run / "graphs").mkdir(parents=True)
    config = GeneratorConfig(seed=42, count=1, output_dir=str(run))

    (run / "manifest.json").write_text(
        json.dumps({"config": config.snapshot()}, ensure_ascii=False, sort_keys=True),
        encoding="utf-8",
    )
    (run / "tasks.jsonl").write_text(
        json.dumps(
            {
                "task_id": "task-001",
                "diagram_id": case.graph.id,
                "image_ref": f"diagrams/{case.graph.id}.png",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    (run / "graphs" / f"{case.graph.id}.json").write_text(
        json.dumps(case.graph.model_dump(mode="json"), ensure_ascii=False, sort_keys=True),
        encoding="utf-8",
    )
    (run / "diagrams" / f"{case.graph.id}.png").write_bytes(case.artifacts.png_bytes)

    payload = build_review_pack(run)
    pack = run / "review_pack"
    assert payload["human_signoff"] == "PENDING"
    assert payload["aggregate"]["images"] == 1
    assert (pack / "contact_sheet.png").is_file()
    assert (pack / "pixel_analysis.json").is_file()
    assert (pack / "review_pack.json").is_file()
    review_text = (pack / "REVIEW.md").read_text(encoding="utf-8")
    assert "HUMAN_SIGNOFF: PENDING" in review_text
    assert "human approval" in review_text
    with Image.open(pack / "contact_sheet.png") as sheet:
        assert sheet.width > 0 and sheet.height > 0


def test_review_pack_rejects_unsafe_image_ref(
    tmp_path: Path, make_rendered_case: Callable[..., RenderedCase]
) -> None:
    case = make_rendered_case(PatternId.TRANSFER)
    run = tmp_path / "run"
    (run / "diagrams").mkdir(parents=True)
    (run / "graphs").mkdir(parents=True)
    config = GeneratorConfig(seed=42, count=1, output_dir=str(run))
    (run / "manifest.json").write_text(
        json.dumps({"config": config.snapshot()}, ensure_ascii=False, sort_keys=True),
        encoding="utf-8",
    )
    (run / "tasks.jsonl").write_text(
        json.dumps(
            {
                "task_id": "task-001",
                "diagram_id": case.graph.id,
                "image_ref": "../escape.png",
            }
        )
        + "\n",
        encoding="utf-8",
    )

    try:
        build_review_pack(run)
    except ValueError as exc:
        assert "unsafe image_ref" in str(exc)
    else:
        raise AssertionError("unsafe image_ref must be rejected")
