"""Deterministic no-image shortcut screening for saved benchmark tasks.

This is a *screening* layer: it finds obvious ways to answer without the image.
Passing it is necessary but not sufficient for a benchmark to require visual
reasoning. It never reads model outputs, images, or hidden oracle reasoning.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from pidfactory.task_schema import BenchmarkTask

_IDENTIFIER_CODES = ("task_id", "diagram_id", "graph_hash", "image_ref")


@dataclass(frozen=True)
class ShortcutFinding:
    """One reproducible, task-level shortcut finding."""

    code: str
    task_id: str
    detail: str

    def to_dict(self) -> dict[str, str]:
        return {"code": self.code, "task_id": self.task_id, "detail": self.detail}


def _answer_tokens(answer: bool | int | str) -> list[str]:
    if isinstance(answer, bool):
        return []
    text = str(answer).strip()
    if len(text) < 3 or text.upper() in {"NONE", "TRUE", "FALSE", "YES", "NO"}:
        return []
    return list(re.findall(r"[A-Za-z][A-Za-z0-9-]+|\d+", text))


def screen_shortcuts(tasks: Sequence[BenchmarkTask]) -> dict[str, Any]:
    """Screen saved tasks for lexical leakage and trivial answer baselines."""
    findings: list[ShortcutFinding] = []
    grouped: dict[str, list[BenchmarkTask]] = defaultdict(list)
    for task in tasks:
        grouped[task.question_family].append(task)
        question = task.question
        if re.search(
            r"\b(?:filled[ -]dot|explicit[ -]dot)\s+(?:junction|node)\b",
            question,
            flags=re.IGNORECASE,
        ) and re.search(r"\b(?:joined|connected|connect)\b", question, flags=re.IGNORECASE):
            findings.append(
                ShortcutFinding(
                    "question_states_marker_semantics",
                    task.task_id,
                    "question names a connected marker style while asking whether connection exists",
                )
            )
        for token in _answer_tokens(task.answer):
            if re.search(rf"(?<!\w){re.escape(token)}(?!\w)", question, flags=re.IGNORECASE):
                findings.append(
                    ShortcutFinding(
                        "answer_in_question_text",
                        task.task_id,
                        f"answer token '{token}' appears in the question text",
                    )
                )
                break
        for key in _IDENTIFIER_CODES:
            value = task.provenance.get(key) if key == "graph_hash" else getattr(task, key, None)
            if isinstance(value, str) and len(value) >= 8 and value in question:
                findings.append(
                    ShortcutFinding(
                        "identifier_in_question_text",
                        task.task_id,
                        f"{key} appears in the question text",
                    )
                )
                break
        if not task.visual_evidence.get("image_regions") and not task.visual_evidence.get(
            "required_regions"
        ):
            findings.append(
                ShortcutFinding(
                    "missing_visual_evidence_declaration",
                    task.task_id,
                    "task declares no image regions needed to answer",
                )
            )

    baseline: dict[str, dict[str, Any]] = {}
    for family, family_tasks in sorted(grouped.items()):
        counts = Counter(str(task.answer) for task in family_tasks)
        majority, hits = counts.most_common(1)[0] if counts else ("", 0)
        fraction = hits / len(family_tasks) if family_tasks else 0.0
        baseline[family] = {
            "tasks": len(family_tasks),
            "majority_answer": majority,
            "majority_hits": hits,
            "majority_fraction": round(fraction, 6),
            "trivial_baseline": len(family_tasks) >= 5 and fraction >= 0.9,
        }
        if baseline[family]["trivial_baseline"]:
            findings.append(
                ShortcutFinding(
                    "trivial_majority_answer",
                    family,
                    f"majority answer '{majority}' covers {fraction:.1%} of {family} tasks",
                )
            )

    flags = Counter(item.code for item in findings)
    return {
        "schema_version": "1.0",
        "claim": "image-independent shortcut screen; passing does not prove visual necessity",
        "tasks_screened": len(tasks),
        "findings": [item.to_dict() for item in findings],
        "flags_by_code": dict(sorted(flags.items())),
        "majority_baseline": baseline,
        "ok": not flags,
    }


__all__ = ["ShortcutFinding", "screen_shortcuts"]
