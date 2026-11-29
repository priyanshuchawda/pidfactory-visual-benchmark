"""Offline mock evaluation, real scoring pipeline, and guarded live-provider gate."""

from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any

from pidfactory.canonical import canonical_hash
from pidfactory.errors import ProviderError
from pidfactory.local_vlm import (
    LOCAL_PROMPT_VERSION,
    LocalLlamaServerAdapter,
    build_local_prompt,
)
from pidfactory.model_io import (
    ModelFacingRequest,
    ProviderResponse,
    image_input_evidence,
    model_request_for_task,
)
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
            status="abstain" if branch == 2 else "ok",
            model=self.model,
            token_usage={"input": 0, "output": 0},
            estimated_cost_usd=0.0,
        )


class LiveProviderAdapter:
    """Explicitly guarded placeholder; no network client is bundled in P0."""

    label = "LIVE"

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

    def answer(self, request: ModelFacingRequest, *, index: int) -> ProviderResponse:
        del request, index
        raise ProviderError(
            "live_provider_adapter_unavailable",
            f"No official {self.provider} SDK adapter is bundled in this offline build.",
            {"provider": self.provider, "model": self.model},
        )


def _adapter_label(adapter: MockAdapter | LiveProviderAdapter | LocalLlamaServerAdapter) -> str:
    if isinstance(adapter, MockAdapter):
        return "MOCK"
    return adapter.label


def _answer_task(
    adapter: MockAdapter | LiveProviderAdapter | LocalLlamaServerAdapter,
    task: BenchmarkTask,
    *,
    run_dir: Path,
    index: int,
) -> ProviderResponse:
    if isinstance(adapter, MockAdapter):
        return adapter.answer(task, index=index)
    request = model_request_for_task(
        task,
        run_dir=run_dir,
        generation_settings={"temperature": 0.0, "seed": 42, "max_tokens": 96},
    )
    return adapter.answer(request, index=index)


def _wrong_answer(answer: ScalarAnswer, answer_type: str) -> ScalarAnswer:
    if answer_type == "boolean":
        return not bool(answer)
    if answer_type == "integer":
        return int(answer) + 1
    return f"WRONG-{answer}"


def score_response(task: BenchmarkTask, response: ProviderResponse) -> ScoreState:
    """Map an adapter response to an explicit scoring state."""
    if response.status not in {"ok", "abstain"}:
        return ScoreState.REQUEST_ERROR
    if task.validation.get("status") != "passed":
        return ScoreState.UNSCORABLE
    if response.status == "abstain":
        return ScoreState.ABSTAIN
    if response.parsed_answer is None:
        try:
            raw_value = json.loads(response.raw_response)
        except json.JSONDecodeError:
            raw_value = None
        if (
            isinstance(raw_value, dict)
            and isinstance(raw_value.get("answer"), str)
            and raw_value["answer"].strip().upper() == "ABSTAIN"
        ):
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


def build_prompt(task_or_question: BenchmarkTask | str, *, prompt_version: str = "v1") -> str:
    """Build the model-facing prompt; never include task_id, answer or oracle."""
    if prompt_version != "v1":
        raise ProviderError("prompt_version_unsupported", "Only prompt v1 is implemented.")
    question = (
        task_or_question.question
        if isinstance(task_or_question, BenchmarkTask)
        else task_or_question
    )
    return (
        "You are answering a question about the provided engineering diagram.\n"
        "Use only the image and the question. The drawing is synthetic for evaluation.\n"
        "If the required visual information is not legible or available, respond with ABSTAIN.\n"
        'Return one JSON object: {"answer": ..., "confidence": null}.\n'
        f"Question: {question}"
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
    adapter: MockAdapter | LiveProviderAdapter | LocalLlamaServerAdapter,
    max_usd: float,
    usd_per_task_ceiling: float = 0.05,
) -> dict[str, Any]:
    """Refuse an evaluation whose worst-case spend cannot fit the hard cap.

    Mock evaluation is always free. Live adapters additionally require the
    explicit opt-in flags enforced by :class:`LiveProviderAdapter`; this check
    happens before any request is attempted.
    """
    is_mock = isinstance(adapter, MockAdapter)
    is_local = isinstance(adapter, LocalLlamaServerAdapter)
    is_billable = isinstance(adapter, LiveProviderAdapter)
    label = "MOCK" if is_mock else "LOCAL" if is_local else "LIVE"
    worst_case = round(len(tasks) * max(0.0, usd_per_task_ceiling), 6) if is_billable else 0.0
    ok = not is_billable or (max_usd > 0 and worst_case <= max_usd)
    result: dict[str, Any] = {
        "label": label,
        "tasks": len(tasks),
        "usd_per_task_ceiling": usd_per_task_ceiling if is_billable else 0.0,
        "worst_case_usd": worst_case,
        "max_usd": max_usd,
        "ok": ok,
        "network_allowed": is_billable,
        "spend_allowed": is_billable,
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
    adapter: MockAdapter | LiveProviderAdapter | LocalLlamaServerAdapter,
    run_dir: Path,
    max_usd: float = 0.0,
    include_pairs: bool = True,
) -> EvaluationResult:
    """Evaluate tasks and persist provider-labeled, reproducible artifacts."""
    preflight = preflight_evaluation(tasks, adapter=adapter, max_usd=max_usd)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "preflight.json").write_text(
        json.dumps(preflight, ensure_ascii=False, sort_keys=True, indent=2), encoding="utf-8"
    )
    input_manifest = {
        "schema_version": "1.0",
        "label": preflight["label"],
        "run_manifest_sha256": hashlib.sha256((run_dir / "manifest.json").read_bytes()).hexdigest()
        if (run_dir / "manifest.json").is_file()
        else None,
        "prompt_version": (
            LOCAL_PROMPT_VERSION if isinstance(adapter, LocalLlamaServerAdapter) else "v1"
        ),
        "generation_settings": {"temperature": 0.0, "seed": 42, "max_tokens": 96},
        "provider_contract": [
            "validated PNG bytes",
            "question",
            "answer response schema",
            "generation settings",
        ],
        "items": (
            [image_input_evidence(task, run_dir=run_dir) for task in tasks]
            if not isinstance(adapter, MockAdapter)
            else []
        ),
    }
    (out_dir / "frozen_inputs.json").write_text(
        json.dumps(input_manifest, ensure_ascii=False, sort_keys=True, indent=2),
        encoding="utf-8",
    )
    records: list[dict[str, Any]] = []
    total_cost = 0.0
    for index, task in enumerate(tasks):
        if isinstance(adapter, LiveProviderAdapter) and total_cost + 0.0 > adapter.max_usd:
            raise ProviderError(
                "budget_exceeded", "Estimated spend would exceed the configured cap."
            )
        response = _answer_task(adapter, task, run_dir=run_dir, index=index)
        state = score_response(task, response)
        total_cost += response.estimated_cost_usd
        if isinstance(adapter, LiveProviderAdapter) and total_cost > adapter.max_usd:
            raise ProviderError("budget_exceeded", "Estimated spend exceeded the configured cap.")
        prompt = (
            build_local_prompt(task.question)
            if isinstance(adapter, LocalLlamaServerAdapter)
            else build_prompt(task)
        )
        assert task.task_id not in prompt
        records.append(
            _response_record(
                task,
                response,
                state,
                label=preflight["label"],
                prompt=prompt,
            )
        )

    pair_evaluation = (
        score_pairs(run_dir=run_dir, base_records=records, adapter=adapter, max_usd=max_usd)
        if include_pairs
        else _empty_pair_evaluation(adapter=adapter, max_usd=max_usd)
    )
    total_cost += pair_evaluation.total_cost

    _write_jsonl(out_dir / "responses.jsonl", records)
    failures = [record for record in records if record["state"] != ScoreState.CORRECT.value]
    _write_jsonl(out_dir / "failures.jsonl", failures)
    _write_jsonl(out_dir / "pair_responses.jsonl", pair_evaluation.responses)
    _write_jsonl(out_dir / "pair_scores.jsonl", pair_evaluation.results)

    state_counts = Counter(record["state"] for record in records)
    correct = state_counts[ScoreState.CORRECT.value]
    scored = state_counts[ScoreState.CORRECT.value] + state_counts[ScoreState.INCORRECT.value]
    attempted = (
        len(records)
        - state_counts[ScoreState.REQUEST_ERROR.value]
        - state_counts[ScoreState.UNSCORABLE.value]
    )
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
        "label": preflight["label"],
        "model": adapter.model,
        "run_dir_name": run_dir.name,
        "max_usd": max_usd,
        "preflight": preflight,
        "total_estimated_cost_usd": round(total_cost, 6),
        "denominators": {
            "tasks_total": len(records),
            "attempted": attempted,
            "scored": scored,
            "excluded": len(records) - scored,
        },
        "state_counts": {key: state_counts.get(key.value, 0) for key in ScoreState},
        "correct": correct,
        "accuracy_scored": correct / scored if scored else None,
        "accuracy_attempted": correct / attempted if attempted else None,
        "macro_family_accuracy": (sum(macro_values) / len(macro_values) if macro_values else None),
        "per_family": family_accuracy,
        "pairs": pair_evaluation.metrics,
        "real_models_evaluated": int(
            preflight["label"] in {"LOCAL", "LIVE"}
            and any(record["state"] != ScoreState.REQUEST_ERROR.value for record in records)
        ),
    }
    if metrics["real_models_evaluated"] == 0:
        metrics["no_real_models_statement"] = (
            "No real multimodal models were evaluated in this run."
        )
    if isinstance(adapter, LocalLlamaServerAdapter):
        metrics["local_runtime"] = adapter.metadata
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
        writer.writerow(["attempted", attempted])
        writer.writerow(["scored", scored])
        writer.writerow(["correct", correct])
        writer.writerow(["accuracy_scored", metrics["accuracy_scored"]])
        writer.writerow(["accuracy_attempted", metrics["accuracy_attempted"]])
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
        "performance": response.performance or {},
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


def _empty_pair_evaluation(
    *, adapter: MockAdapter | LiveProviderAdapter | LocalLlamaServerAdapter, max_usd: float
) -> PairEvaluation:
    return PairEvaluation(
        metrics={
            "label": _adapter_label(adapter),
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
            "contract": "pair evaluation disabled for this run",
        },
        results=[],
        responses=[],
        total_cost=0.0,
    )


def score_pairs(
    *,
    run_dir: Path,
    base_records: list[dict[str, Any]],
    adapter: MockAdapter | LiveProviderAdapter | LocalLlamaServerAdapter,
    max_usd: float = 0.0,
) -> PairEvaluation:
    """Score both members of every saved pair against their shared key contract.

    A ``layout_invariant`` pair must produce the same answer on both images; a
    ``topology_counterfactual`` pair must change its answer. The base member is
    reused from the main evaluation so the pair contract is checked against the
    exact response already scored, not a second simulated call.
    """
    label = _adapter_label(adapter)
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
        response = _answer_task(adapter, variant_task, run_dir=run_dir, index=index)
        state = score_response(variant_task, response)
        total_cost += response.estimated_cost_usd
        if isinstance(adapter, LiveProviderAdapter) and total_cost > adapter.max_usd:
            raise ProviderError("budget_exceeded", "Estimated spend exceeded the configured cap.")
        variant_record = _response_record(
            variant_task,
            response,
            state,
            label=label,
            prompt=(
                build_local_prompt(variant_task.question)
                if isinstance(adapter, LocalLlamaServerAdapter)
                else build_prompt(variant_task)
            ),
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
