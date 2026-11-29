"""First-class paired scoring contract tests (mock only, zero spend)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from pidfactory.config import load_config
from pidfactory.evaluate import MockAdapter, evaluate_tasks
from pidfactory.tasks import load_tasks

pytestmark = pytest.mark.integration


def _run(tmp_path: Path, name: str, cached_generate_run) -> Path:
    out = tmp_path / name
    config = load_config(
        seed=42,
        count=8,
        max_attempts=120,
        balance_families=True,
        output_dir=str(out),
    )
    cached_generate_run(config, out)
    return out


def test_pair_scoring_writes_contract_artifacts(tmp_path: Path, cached_generate_run) -> None:
    run = _run(tmp_path, "run", cached_generate_run)
    manifest = json.loads((run / "manifest.json").read_text(encoding="utf-8"))
    result = evaluate_tasks(
        load_tasks(run),
        out_dir=run / "evaluations" / "mock",
        adapter=MockAdapter(),
        run_dir=run,
    )
    pair_metrics = result.metrics["pairs"]
    expected_pairs = len(manifest["pairs"])
    assert pair_metrics["pairs_total"] == expected_pairs
    assert pair_metrics["label"] == "MOCK"
    assert pair_metrics["total_estimated_cost_usd"] == 0.0
    assert (run / "evaluations" / "mock" / "pair_scores.jsonl").is_file()
    assert (run / "evaluations" / "mock" / "pair_responses.jsonl").is_file()
    assert (run / "evaluations" / "mock" / "pair_metrics.json").is_file()

    scores = [
        json.loads(line)
        for line in (run / "evaluations" / "mock" / "pair_scores.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
        if line.strip()
    ]
    assert len(scores) == expected_pairs
    for pair, score in zip(manifest["pairs"], scores, strict=True):
        expected = "equal" if pair["pair_type"] == "layout_invariant" else "different"
        assert score["expected_relation"] == expected
        assert score["pair_correct"] == (score["both_correct"] and score["relation_correct"])
        assert score["base_state"] in {
            "correct",
            "incorrect",
            "abstain",
            "invalid_response",
            "request_error",
        }
        assert score["variant_state"] in {
            "correct",
            "incorrect",
            "abstain",
            "invalid_response",
            "request_error",
        }


def test_pair_scoring_tolerates_runs_without_manifest(tmp_path: Path) -> None:
    result = evaluate_tasks(
        [],
        out_dir=tmp_path / "eval",
        adapter=MockAdapter(),
        run_dir=tmp_path,
    )
    assert result.metrics["pairs"]["pairs_total"] == 0
    assert result.metrics["pairs"]["strict_pair_accuracy"] is None
