"""Offline mock evaluation, real scoring pipeline, and guarded live-provider gate."""

from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from collections.abc import Sequence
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


def preflight_evaluation(
    tasks: Sequence[BenchmarkTask],
    *,
    adapter: MockAdapter | LiveProviderAdapter,
    max_usd: float,
    usd_per_task_ceiling: float = 0.05,
) -> dict[str, Any]:
    """Refuse an evaluation whose worst-case spend cannot fit the hard cap.

    Mock evaluation is always free. Live adapters additionally require the
    explicit opt-in flags enforced by :class:`LiveProviderAdapter`; this check
    happens before any request is attempted.
    """
    is_mock = isinstance(adapter, MockAdapter)
    worst_case = 0.0 if is_mock else round(len(tasks) * max(0.0, usd_per_task_ceiling), 6)
    ok = is_mock or (max_usd > 0 and worst_case <= max_usd)
    result: dict[str, Any] = {
        "label": "MOCK" if is_mock else "LIVE",
        "tasks": len(tasks),
        "usd_per_task_ceiling": 0.0 if is_mock else usd_per_task_ceiling,
        "worst_case_usd": worst_case,
        "max_usd": max_usd,
        "ok": ok,
        "network_allowed": not is_mock,
        "spend_allowed": not is_mock,
    }
    if not ok:
        raise ProviderError(
            "budget_preflight_failed",
            "Worst-case estimated spend exceeds the configured cap; no request was sent.",
            result,
        )
    return result


def evaluate_tasks(
    tasks: list[BenchmarkTask],
    *,
    out_dir: Path,
    adapter: MockAdapter | LiveProviderAdapter,
    run_dir: Path,
    max_usd: float = 0.0,
) -> EvaluationResult:
    """Run scoring over tasks and persist traceable, mock-labeled artifacts."""
    preflight = preflight_evaluation(tasks, adapter=adapter, max_usd=max_usd)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "preflight.json").write_text(
        json.dumps(preflight, ensure_ascii=False, sort_keys=True, indent=2), encoding="utf-8"
    )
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
            _response_record(
                task,
                response,
                state,
                label="MOCK" if isinstance(adapter, MockAdapter) else "LIVE",
                prompt=prompt,
            )
        )

    pair_evaluation = score_pairs(
        run_dir=run_dir,
        base_records=records,
        adapter=adapter,
        max_usd=max_usd,
    )
    total_cost += pair_evaluation.total_cost

    _write_jsonl(out_dir / "responses.jsonl", records)
    failures = [record for record in records if record["state"] != ScoreState.CORRECT.value]
    _write_jsonl(out_dir / "failures.jsonl", failures)
    _write_jsonl(out_dir / "pair_responses.jsonl", pair_evaluation.responses)
    _write_jsonl(out_dir / "pair_scores.jsonl", pair_evaluation.results)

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
        "preflight": preflight,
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
        "pairs": pair_evaluation.metrics,
        "real_models_evaluated": 0,
        "no_real_models_statement": "No real multimodal models were evaluated in this run.",
    }
    (out_dir / "metrics.json").write_text(
        json.dumps(metrics, ensure_ascii=False, sort_keys=True, indent=2),
        encoding="utf-8",
    )
    (out_dir / "pair_metrics.json").write_text(
        json.dumps(pair_evaluation.metrics, ensure_ascii=False, sort_keys=True, indent=2),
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
        writer.writerow(["pairs_total", pair_evaluation.metrics["pairs_total"]])
        writer.writerow(["pairs_scorable", pair_evaluation.metrics["pairs_scorable"]])
        writer.writerow(["strict_pair_accuracy", pair_evaluation.metrics["strict_pair_accuracy"]])
        writer.writerow(["relation_accuracy", pair_evaluation.metrics["relation_accuracy"]])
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


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    return [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]


def _response_record(
    task: BenchmarkTask,
    response: ProviderResponse,
    state: ScoreState,
    *,
    label: str,
    prompt: str,
) -> dict[str, Any]:
    """Build one traceable response record shared by main and pair scoring."""
    return {
        "task_id": task.task_id,
        "diagram_id": task.diagram_id,
        "question_family": task.question_family,
        "pattern": str(task.oracle.get("program", "")),
        "label": label,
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


def _normalized_prediction(parsed: object | None, answer_type: str) -> ScalarAnswer | None:
    if parsed is None:
        return None
    try:
        return normalize_answer(parsed, AnswerType(answer_type))
    except ValueError:
        return None


@dataclass
class PairEvaluation:
    """Per-pair scoring results plus aggregate contract metrics."""

    metrics: dict[str, Any]
    results: list[dict[str, Any]]
    responses: list[dict[str, Any]]
    total_cost: float


def score_pairs(
    *,
    run_dir: Path,
    base_records: list[dict[str, Any]],
    adapter: MockAdapter | LiveProviderAdapter,
    max_usd: float = 0.0,
) -> PairEvaluation:
    """Score both members of every saved pair against their shared key contract.

    A ``layout_invariant`` pair must produce the same answer on both images; a
    ``topology_counterfactual`` pair must change its answer. The base member is
    reused from the main evaluation so the pair contract is checked against the
    exact response already scored, not a second simulated call.
    """
    label = "MOCK" if isinstance(adapter, MockAdapter) else "LIVE"
    manifest_path = run_dir / "manifest.json"
    if not manifest_path.is_file():
        return PairEvaluation(
            metrics={
                "label": label,
                "model": adapter.model,
                "max_usd": max_usd,
                "total_estimated_cost_usd": 0.0,
                "pairs_total": 0,
                "pairs_scorable": 0,
                "both_correct": 0,
                "both_correct_rate": None,
                "relation_accuracy": None,
                "strict_pair_accuracy": None,
                "by_type": {},
                "contract": (
                    "layout pairs require an equal answer; topology counterfactuals "
                    "require a different answer"
                ),
            },
            results=[],
            responses=[],
            total_cost=0.0,
        )
    pair_tasks = [
        BenchmarkTask.model_validate(record) for record in _read_jsonl(run_dir / "pairs.jsonl")
    ]
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    declared = manifest.get("pairs", [])
    pair_records = [item for item in declared if isinstance(item, dict)]
    base_by_id = {record["task_id"]: record for record in base_records}
    task_by_id = {task.task_id: task for task in pair_tasks}

    results: list[dict[str, Any]] = []
    responses: list[dict[str, Any]] = []
    total_cost = 0.0
    for index, pair in enumerate(pair_records):
        base_id = str(pair.get("base_task_id", ""))
        variant_id = str(pair.get("variant_task_id", ""))
        base_record = base_by_id.get(base_id)
        variant_task = task_by_id.get(variant_id)
        if base_record is None or variant_task is None:
            results.append(
                {
                    "pair_id": pair.get("pair_id", ""),
                    "pair_type": pair.get("pair_type", ""),
                    "base_task_id": base_id,
                    "variant_task_id": variant_id,
                    "base_state": "missing",
                    "variant_state": "missing",
                    "expected_relation": "",
                    "predicted_relation": "unscorable",
                    "both_correct": False,
                    "relation_correct": False,
                    "pair_correct": False,
                    "error": "missing_pair_member",
                }
            )
            continue

        if isinstance(adapter, LiveProviderAdapter) and total_cost > adapter.max_usd:
            raise ProviderError(
                "budget_exceeded", "Estimated spend would exceed the configured cap."
            )
        response = adapter.answer(variant_task, index=index)
        state = score_response(variant_task, response)
        total_cost += response.estimated_cost_usd
        if isinstance(adapter, LiveProviderAdapter) and total_cost > adapter.max_usd:
            raise ProviderError("budget_exceeded", "Estimated spend exceeded the configured cap.")
        variant_record = _response_record(
            variant_task,
            response,
            state,
            label=label,
            prompt=build_prompt(variant_task),
        )
        responses.append(variant_record)

        expected = "equal" if pair.get("pair_type") == "layout_invariant" else "different"
        base_prediction = _normalized_prediction(
            base_record.get("parsed_answer"), variant_task.answer_type
        )
        variant_prediction = _normalized_prediction(
            response.parsed_answer, variant_task.answer_type
        )
        if base_prediction is None or variant_prediction is None:
            predicted = "unscorable"
        else:
            predicted = "equal" if base_prediction == variant_prediction else "different"
        both_correct = (
            base_record.get("state") == ScoreState.CORRECT.value and state is ScoreState.CORRECT
        )
        relation_correct = predicted == expected
        results.append(
            {
                "pair_id": pair.get("pair_id", ""),
                "pair_type": pair.get("pair_type", ""),
                "base_task_id": base_id,
                "variant_task_id": variant_id,
                "base_state": base_record.get("state", "unknown"),
                "variant_state": state.value,
                "base_answer": pair.get("base_answer"),
                "variant_answer": pair.get("variant_answer"),
                "expected_relation": expected,
                "predicted_relation": predicted,
                "both_correct": both_correct,
                "relation_correct": relation_correct,
                "pair_correct": both_correct and relation_correct,
            }
        )

    scorable = [
        item
        for item in results
        if item["base_state"] in {ScoreState.CORRECT.value, ScoreState.INCORRECT.value}
        and item["variant_state"] in {ScoreState.CORRECT.value, ScoreState.INCORRECT.value}
    ]
    by_type: dict[str, dict[str, float | int | None]] = {}
    for pair_type in sorted({str(item["pair_type"]) for item in results}):
        members = [item for item in results if item["pair_type"] == pair_type]
        by_type[pair_type] = {
            "pairs": len(members),
            "strict_pair_accuracy": (
                sum(1 for item in members if item["pair_correct"]) / len(members)
                if members
                else None
            ),
        }
    metrics: dict[str, Any] = {
        "label": label,
        "model": adapter.model,
        "max_usd": max_usd,
        "total_estimated_cost_usd": round(total_cost, 6),
        "pairs_total": len(results),
        "pairs_scorable": len(scorable),
        "both_correct": sum(1 for item in results if item["both_correct"]),
        "both_correct_rate": (
            sum(1 for item in results if item["both_correct"]) / len(results) if results else None
        ),
        "relation_accuracy": (
            sum(1 for item in scorable if item["relation_correct"]) / len(scorable)
            if scorable
            else None
        ),
        "strict_pair_accuracy": (
            sum(1 for item in results if item["pair_correct"]) / len(results) if results else None
        ),
        "by_type": by_type,
        "contract": (
            "layout pairs require an equal answer; topology counterfactuals "
            "require a different answer"
        ),
    }
    return PairEvaluation(
        metrics=metrics,
        results=results,
        responses=responses,
        total_cost=total_cost,
    )
