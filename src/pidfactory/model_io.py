"""Minimal, answer-key-free model request and response contracts."""

from __future__ import annotations

import hashlib
import io
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from PIL import Image

from pidfactory.errors import ValidationError
from pidfactory.task_schema import BenchmarkTask


@dataclass(frozen=True)
class ModelFacingRequest:
    """Only the diagram bytes, question, response schema, and sampling settings."""

    image_bytes: bytes
    question: str
    response_schema: dict[str, Any]
    generation_settings: dict[str, Any]


@dataclass(frozen=True)
class ProviderResponse:
    """Normalized inference result; reasoning traces are intentionally omitted."""

    raw_response: str
    parsed_answer: object | None
    status: str
    model: str
    latency_ms: int = 0
    token_usage: dict[str, int] | None = None
    estimated_cost_usd: float = 0.0
    performance: dict[str, Any] | None = None


class ModelProvider(Protocol):
    """Provider-neutral boundary for real models; no benchmark task is accepted."""

    label: str
    model: str

    @property
    def metadata(self) -> dict[str, Any]: ...

    def answer(self, request: ModelFacingRequest, *, index: int) -> ProviderResponse: ...


def answer_response_schema(answer_type: str) -> dict[str, Any]:
    """Return a constrained JSON schema for one supported scalar answer."""
    answer_schema: dict[str, str]
    if answer_type == "boolean":
        answer_schema = {"type": "boolean"}
    elif answer_type == "integer":
        answer_schema = {"type": "integer"}
    elif answer_type == "tag":
        answer_schema = {"type": "string"}
    else:
        raise ValidationError(
            "answer_type_unsupported", "Only boolean, integer, and tag answers are supported."
        )
    return {
        "type": "object",
        "properties": {
            "answer": {"anyOf": [answer_schema, {"const": "ABSTAIN"}]},
            "confidence": {"anyOf": [{"type": "number"}, {"type": "null"}]},
        },
        "required": ["answer", "confidence"],
        "additionalProperties": False,
    }


def model_request_for_task(
    task: BenchmarkTask,
    *,
    run_dir: Path,
    generation_settings: dict[str, Any],
) -> ModelFacingRequest:
    """Validate and strip a benchmark task down to its safe model-facing inputs."""
    if task.validation.get("status") != "passed":
        raise ValidationError("task_not_validated", "Local inference requires a validated task.")
    root = run_dir.resolve(strict=True)
    image_path = (root / task.image_ref).resolve(strict=True)
    try:
        image_path.relative_to(root)
    except ValueError as exc:
        raise ValidationError(
            "image_path_outside_run", "Task image reference resolves outside the run directory."
        ) from exc
    image_bytes = image_path.read_bytes()
    actual_hash = hashlib.sha256(image_bytes).hexdigest()
    expected_hash = str(task.provenance.get("png_hash", ""))
    if not expected_hash or actual_hash != expected_hash:
        raise ValidationError(
            "image_hash_mismatch",
            "Task image bytes do not match the validated PNG hash.",
            {"task_id": task.task_id, "expected": expected_hash, "actual": actual_hash},
        )
    try:
        with Image.open(io.BytesIO(image_bytes)) as image:
            image.verify()
            if image.format != "PNG":
                raise ValueError("image is not PNG")
    except (OSError, ValueError) as exc:
        raise ValidationError(
            "invalid_model_image", "Validated task image could not be decoded as PNG."
        ) from exc
    return ModelFacingRequest(
        image_bytes=image_bytes,
        question=task.question,
        response_schema=answer_response_schema(task.answer_type),
        generation_settings=dict(generation_settings),
    )


def image_input_evidence(
    task: BenchmarkTask,
    *,
    run_dir: Path,
    prompt: str,
    generation_settings: dict[str, Any],
) -> dict[str, Any]:
    """Return reproducibility metadata without adding it to the model request."""
    request = model_request_for_task(task, run_dir=run_dir, generation_settings={})
    with Image.open(io.BytesIO(request.image_bytes)) as image:
        width, height = image.size
    return {
        "task_id": task.task_id,
        "question_family": task.question_family,
        "answer_type": task.answer_type,
        "question": task.question,
        "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
        "response_schema_sha256": hashlib.sha256(
            json.dumps(
                answer_response_schema(task.answer_type), sort_keys=True, separators=(",", ":")
            ).encode("utf-8")
        ).hexdigest(),
        "generation_settings": dict(generation_settings),
        "image_sha256": hashlib.sha256(request.image_bytes).hexdigest(),
        "image_width": width,
        "image_height": height,
    }
