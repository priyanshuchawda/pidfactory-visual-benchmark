"""Serialized benchmark task construction shared by generation and pair builders."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from pidfactory.canonical import canonical_hash
from pidfactory.config import GENERATOR_VERSION
from pidfactory.domain.graph import semantic_graph_hash
from pidfactory.domain.schema import DiagramGraph
from pidfactory.layout.geometry import GeometryIR
from pidfactory.oracle import QuestionSpec


class BenchmarkTask(BaseModel):
    """One JSONL benchmark record. Oracle data is stored but never sent to a model."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: str = "1.0"
    task_id: str
    diagram_id: str
    image_ref: str
    question: str
    answer: bool | int | str
    answer_type: str
    accepted_answers: list[bool | int | str]
    solution: str
    question_family: str
    difficulty: dict[str, int] = Field(default_factory=dict)
    oracle: dict[str, Any] = Field(default_factory=dict)
    visual_evidence: dict[str, Any] = Field(default_factory=dict)
    validation: dict[str, Any] = Field(default_factory=dict)
    provenance: dict[str, Any] = Field(default_factory=dict)
    pair_id: str | None = None
    pair_type: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(mode="json")

    def semantic_hash(self) -> str:
        """Hash image-independent question/answer/graph content only."""
        return canonical_hash(
            {
                "graph_hash": self.provenance.get("graph_hash"),
                "question_family": self.question_family,
                "question": self.question,
                "answer": self.answer,
                "answer_type": self.answer_type,
                "program": self.oracle.get("program"),
                "arguments": self.oracle.get("arguments"),
            }
        )


def _image_regions(
    geometry: GeometryIR,
    spec: QuestionSpec,
    *,
    png_width: int,
    png_height: int,
) -> list[dict[str, Any]]:
    scale_x = png_width / geometry.canvas.width
    scale_y = png_height / geometry.canvas.height
    regions: list[dict[str, Any]] = []
    for owner_id in sorted(set(spec.component_ids)):
        box = geometry.component_boxes.get(owner_id)
        if box is None:
            continue
        regions.append(
            {
                "owner_id": owner_id,
                "box": [
                    round(box.x * scale_x, 2),
                    round(box.y * scale_y, 2),
                    round(box.width * scale_x, 2),
                    round(box.height * scale_y, 2),
                ],
            }
        )
    return regions


def build_task(
    *,
    graph: DiagramGraph,
    spec: QuestionSpec,
    geometry: GeometryIR,
    image_ref: str,
    svg_hash: str,
    png_hash: str,
    seed: int,
    png_width: int,
    png_height: int,
    validation_status: str = "passed",
    validation_layers: list[str] | None = None,
    render_profile: str = "benchmark_clean",
    pair_id: str | None = None,
    pair_type: str | None = None,
    task_id_suffix: str = "",
    rewrite_history: list[dict[str, object]] | None = None,
    complexity: dict[str, object] | None = None,
) -> BenchmarkTask:
    """Build a canonical task record from validated artifacts."""
    base_key = f"{graph.id}|{spec.family.value}|{spec.program}|{spec.prompt}|{spec.answer}"
    task_id = f"t-{canonical_hash(base_key)[:16]}"
    if task_id_suffix:
        task_id = f"{task_id}-{task_id_suffix}"
    path = image_ref.replace("\\", "/")
    diagram_id = path.rsplit("/", 1)[-1].removesuffix(".png")
    return BenchmarkTask(
        task_id=task_id,
        diagram_id=diagram_id,
        image_ref=path,
        question=spec.prompt,
        answer=spec.answer,
        answer_type=spec.answer_type.value,
        accepted_answers=list(spec.accepted_answers),
        solution=spec.solution,
        question_family=spec.family.value,
        difficulty=dict(spec.difficulty),
        oracle=spec.grounding_dict(),
        visual_evidence={
            "component_ids": list(spec.component_ids),
            "edge_ids": list(spec.edge_ids),
            "image_regions": _image_regions(
                geometry, spec, png_width=png_width, png_height=png_height
            ),
        },
        validation={
            "status": validation_status,
            "layers": validation_layers or ["graph", "geometry", "image", "oracle", "task"],
        },
        provenance={
            "seed": seed,
            "generator_version": GENERATOR_VERSION,
            "graph_hash": semantic_graph_hash(graph),
            "svg_hash": svg_hash,
            "png_hash": png_hash,
            "layout_key": graph.layout_key,
            "profile": graph.profile,
            "image_profile": render_profile,
            "legend_version": graph.legend_version,
            "pattern_id": graph.pattern_id.value,
            "rule_profile": graph.metadata.get("rule_profile", ""),
            "rewrite_history": rewrite_history or [],
            "complexity": complexity or {},
        },
        pair_id=pair_id,
        pair_type=pair_type,
    )
