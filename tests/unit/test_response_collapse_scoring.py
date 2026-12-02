import json
from pathlib import Path

from scripts.score_response_collapse_run import score_run


def _write_jsonl(path: Path, rows: list[dict[str, object]]) -> None:
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))


def test_scoring_separates_strict_format_from_semantic_recovery(tmp_path: Path) -> None:
    requests = [
        {
            "request_id": "r-image",
            "task_id": "t1",
            "request_sha256": "sha-image",
            "evidence_representation": "image",
            "response_format": "boolean_json",
            "level": "direction",
            "choice_map": None,
            "question": "Is the arrow directed from source to target?",
            "image": "images/t1.png",
        },
        {
            "request_id": "r-text",
            "task_id": "t1",
            "request_sha256": "sha-text",
            "evidence_representation": "typed_graph_json",
            "response_format": "boolean_json",
            "level": "direction",
            "choice_map": None,
            "question": "Is the arrow directed from source to target?",
            "image": None,
        },
    ]
    raw = [
        {
            "request_id": "r-image",
            "request_sha256": "sha-image",
            "status": "invalid_response",
            "raw_response": '```json\n{"answer": true}\n```',
        },
        {
            "request_id": "r-text",
            "request_sha256": "sha-text",
            "status": "ok",
            "raw_response": '{"answer": true}',
        },
    ]
    key = {
        "request_answer_mappings": [
            {"request_id": "r-image", "answer": True},
            {"request_id": "r-text", "answer": True},
        ],
        "answers": [{"task_id": "t1", "answer": True}],
    }
    requests_path = tmp_path / "requests.jsonl"
    raw_path = tmp_path / "raw.jsonl"
    key_path = tmp_path / "owner.json"
    _write_jsonl(requests_path, requests)
    _write_jsonl(raw_path, raw)
    key_path.write_text(json.dumps(key))

    scored, summary = score_run(requests_path, raw_path, key_path)

    assert [row["strict_correct_local_score_only"] for row in scored] == [False, True]
    assert [row["semantic_correct_local_score_only"] for row in scored] == [True, True]
    assert summary["overall"] == {
        "semantic_correct": 2,
        "semantic_answered": 2,
        "strict_correct": 1,
        "strict_valid": 1,
    }


def test_scoring_preserves_missing_requests_and_rejects_wrong_fingerprint(tmp_path: Path) -> None:
    request = {
        "request_id": "r1",
        "task_id": "t1",
        "request_sha256": "expected",
        "evidence_representation": "image",
        "response_format": "boolean_json",
        "level": "direction",
        "choice_map": None,
        "question": "Is the arrow directed from source to target?",
        "image": "images/t1.png",
    }
    requests_path = tmp_path / "requests.jsonl"
    raw_path = tmp_path / "raw.jsonl"
    key_path = tmp_path / "owner.json"
    _write_jsonl(requests_path, [request])
    _write_jsonl(raw_path, [])
    key_path.write_text(
        json.dumps(
            {
                "request_answer_mappings": [{"request_id": "r1", "answer": True}],
                "answers": [{"task_id": "t1", "answer": True}],
            }
        )
    )
    scored, summary = score_run(requests_path, raw_path, key_path)
    assert scored[0]["status"] == "missing"
    assert summary["missing_count"] == 1

    _write_jsonl(raw_path, [{"request_id": "r1", "request_sha256": "wrong"}])
    try:
        score_run(requests_path, raw_path, key_path)
    except ValueError as error:
        assert "fingerprint mismatch" in str(error)
    else:
        raise AssertionError("expected mismatched request fingerprint to be rejected")
