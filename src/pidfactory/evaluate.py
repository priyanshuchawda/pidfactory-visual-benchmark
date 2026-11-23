"""Offline mock evaluation, real scoring pipeline, and guarded live-provider gate."""

from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any

from pidfactory.canonical import canonical_hash
from pidfactory.errors import ProviderError
from pidfactory.oracle import (
    AnswerType,
    ScalarAnswer,
    answer_matches,
    normalize_answer,
    question_spec_from_task,
)
from pidfactory.task_schema import BenchmarkTask


class ScoreState(StrEnum):
    CORRECT = "correct"
    INCORRECT = "incorrect"
    ABSTAIN = "abstain"
    INVALID_RESPONSE = "invalid_response"
    REQUEST_ERROR = "request_error"
    UNSCORABLE = "unscorable"


@dataclass(frozen=True)
class ProviderResponse:
    """Adapter response contract; no credentials or hidden reasoning are stored."""

    raw_response: str
    parsed_answer: object | None
    status: str
    model: str
    latency_ms: int = 0
    token_usage: dict[str, int] | None = None
    estimated_cost_usd: float = 0.0


class MockAdapter:
    """Deterministic fake adapter exercising every scoring branch."""

    model = "mock/deterministic-v1"

    def answer(
        self,
        task: BenchmarkTask,
        *,
        index: int,
        prompt_version: str = "v1",
    ) -> ProviderResponse:
        branch = index % 5
        if branch == 0:
            value: object = task.answer
            raw = json.dumps({"answer": value, "confidence": None})
        elif branch == 1:
            value = _wrong_answer(task.answer, task.answer_type)
            raw = json.dumps({"answer": value, "confidence": None})
        elif branch == 2:
            value = None
            raw = json.dumps({"answer": "ABSTAIN", "confidence": None})
        elif branch == 3:
            value = None
            raw = "this is not JSON"
        else:
            value = None
            raw = json.dumps({"error": "simulated_request_error"})
            return ProviderResponse(
                raw_response=raw,
                parsed_answer=value,
                status="error",
                model=self.model,
                token_usage={"input": 0, "output": 0},
                estimated_cost_usd=0.0,
            )
        return ProviderResponse(
            raw_response=raw,
            parsed_answer=value,
            status="ok",
            model=self.model,
            token_usage={"input": 0, "output": 0},
            estimated_cost_usd=0.0,
        )


class LiveProviderAdapter:
    """Explicitly guarded placeholder; no network client is bundled in P0."""

    def __init__(
        self,
        *,
        provider: str,
        model: str,
        allow_network: bool,
        allow_spend: bool,
        max_usd: float,
    ) -> None:
        if not allow_network or not allow_spend or max_usd <= 0:
            raise ProviderError(
                "live_provider_not_permitted",
                "Live providers require --allow-network, --allow-spend and a positive --max-usd.",
                {"provider": provider, "model": model, "max_usd": max_usd},
            )
        self.provider = provider
        self.model = model
        self.max_usd = max_usd

    def answer(self, task: BenchmarkTask, *, index: int) -> ProviderResponse:
        raise ProviderError(
            "live_provider_adapter_unavailable",
            f"No official {self.provider} SDK adapter is bundled in this offline build.",
            {"provider": self.provider, "model": self.model},
        )


def _wrong_answer(answer: ScalarAnswer, answer_type: str) -> ScalarAnswer:
    if answer_type == "boolean":
        return not bool(answer)
    if answer_type == "integer":
        return int(answer) + 1
    return f"WRONG-{answer}"


def score_response(task: BenchmarkTask, response: ProviderResponse) -> ScoreState:
    """Map an adapter response to an explicit scoring state."""
    if response.status != "ok":
        return ScoreState.REQUEST_ERROR
    if task.validation.get("status") != "passed":
        return ScoreState.UNSCORABLE
    if response.parsed_answer is None:
        if "ABSTAIN" in response.raw_response.upper():
            return ScoreState.ABSTAIN
        return ScoreState.INVALID_RESPONSE
    try:
        answer_type = AnswerType(task.answer_type)
        normalized = normalize_answer(response.parsed_answer, answer_type)
    except ValueError:
        return ScoreState.INVALID_RESPONSE
    if not answer_matches(question_spec_from_task(task), normalized):
        return ScoreState.INCORRECT
    return ScoreState.CORRECT


def build_prompt(task: BenchmarkTask, *, prompt_version: str = "v1") -> str:
    """Build the model-facing prompt; never include task_id, answer or oracle."""
    if prompt_version != "v1":
        raise ProviderError("prompt_version_unsupported", "Only prompt v1 is implemented.")
    return (
        "You are answering a question about the provided engineering diagram.\n"
        "Use only the image and the question. The drawing is synthetic for evaluation.\n"
        "If the required visual information is not legible or available, respond with ABSTAIN.\n"
        'Return one JSON object: {"answer": ..., "confidence": null}.\n'
        f"Question: {task.question}"
    )


@dataclass
class EvaluationResult:
    """Evaluation artifacts and derived metrics."""

    out_dir: Path
    records: list[dict[str, Any]]
    metrics: dict[str, Any]


def evaluate_tasks(
    tasks: list[BenchmarkTask],
    *,
    out_dir: Path,
    adapter: MockAdapter | LiveProviderAdapter,
    run_dir: Path,
    max_usd: float = 0.0,
) -> EvaluationResult:
    """Run scoring over tasks and persist traceable, mock-labeled artifacts."""
    out_dir.mkdir(parents=True, exist_ok=True)
    records: list[dict[str, Any]] = []
    total_cost = 0.0
    for index, task in enumerate(tasks):
        if isinstance(adapter, LiveProviderAdapter) and total_cost + 0.0 > adapter.max_usd:
            raise ProviderError(
                "budget_exceeded", "Estimated spend would exceed the configured cap."
            )
        response = adapter.answer(task, index=index)
        state = score_response(task, response)
        total_cost += response.estimated_cost_usd
        if isinstance(adapter, LiveProviderAdapter) and total_cost > adapter.max_usd:
            raise ProviderError("budget_exceeded", "Estimated spend exceeded the configured cap.")
        prompt = build_prompt(task)
        assert task.task_id not in prompt
        records.append(
            {
                "task_id": task.task_id,
                "diagram_id": task.diagram_id,
                "question_family": task.question_family,
                "pattern": str(task.oracle.get("program", "")),
                "label": "MOCK" if isinstance(adapter, MockAdapter) else "LIVE",
                "model": response.model,
                "prompt_sha256": canonical_hash(prompt),
                "image_ref": task.image_ref,
                "raw_response": response.raw_response,
                "parsed_answer": response.parsed_answer,
                "state": state.value,
                "latency_ms": response.latency_ms,
                "token_usage": response.token_usage or {},
                "estimated_cost_usd": response.estimated_cost_usd,
            }
        )

    _write_jsonl(out_dir / "responses.jsonl", records)
    failures = [record for record in records if record["state"] != ScoreState.CORRECT.value]
    _write_jsonl(out_dir / "failures.jsonl", failures)

    state_counts = Counter(record["state"] for record in records)
    scored = state_counts[ScoreState.CORRECT.value] + state_counts[ScoreState.INCORRECT.value]
    by_family: dict[str, Counter[str]] = defaultdict(Counter)
    for record in records:
        by_family[record["question_family"]][record["state"]] += 1
    family_accuracy: dict[str, float | None] = {}
    for family, counts in sorted(by_family.items()):
        family_scored = counts[ScoreState.CORRECT.value] + counts[ScoreState.INCORRECT.value]
        family_accuracy[family] = (
            counts[ScoreState.CORRECT.value] / family_scored if family_scored else None
        )
    macro_values = [value for value in family_accuracy.values() if value is not None]
    metrics: dict[str, Any] = {
        "label": "MOCK" if isinstance(adapter, MockAdapter) else "LIVE",
        "model": adapter.model,
        "run_dir_name": run_dir.name,
        "max_usd": max_usd,
        "total_estimated_cost_usd": round(total_cost, 6),
        "denominators": {
            "tasks_total": len(records),
            "scored": scored,
            "excluded": len(records) - scored,
        },
        "state_counts": {key: state_counts.get(key.value, 0) for key in ScoreState},
        "accuracy_scored": state_counts[ScoreState.CORRECT.value] / scored if scored else None,
        "macro_family_accuracy": (sum(macro_values) / len(macro_values) if macro_values else None),
        "per_family": family_accuracy,
        "real_models_evaluated": 0,
        "no_real_models_statement": "No real multimodal models were evaluated in this run.",
    }
    (out_dir / "metrics.json").write_text(
        json.dumps(metrics, ensure_ascii=False, sort_keys=True, indent=2),
        encoding="utf-8",
    )
    with (out_dir / "metrics.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["metric", "value"])
        writer.writerow(["label", metrics["label"]])
        writer.writerow(["model", metrics["model"]])
        writer.writerow(["tasks_total", len(records)])
        writer.writerow(["scored", scored])
        writer.writerow(["accuracy_scored", metrics["accuracy_scored"]])
        for key, value in metrics["state_counts"].items():
            writer.writerow([f"state_{key}", value])
    return EvaluationResult(out_dir=out_dir, records=records, metrics=metrics)


def _write_jsonl(path: Path, records: list[dict[str, Any]]) -> None:
    path.write_text(
        "".join(
            json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n" for record in records
        ),
        encoding="utf-8",
    )
