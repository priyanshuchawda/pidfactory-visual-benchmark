"""Local, static benchmark reports with explicit mock-data labeling."""

from __future__ import annotations

import csv
import html
import json
from pathlib import Path
from typing import Any

from pidfactory.errors import ValidationError
from pidfactory.shortcuts import screen_shortcuts
from pidfactory.tasks import load_manifest, load_pair_tasks, load_tasks


def _load_metrics(eval_dirs: list[Path]) -> list[dict[str, Any]]:
    metrics: list[dict[str, Any]] = []
    for eval_dir in eval_dirs:
        path = eval_dir / "metrics.json"
        if not path.is_file():
            continue
        loaded: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
        metrics.append(loaded)
    return metrics


def _gallery_rows(run_dir: Path, tasks: list[Any], limit: int = 8) -> str:
    rows: list[str] = []
    for task in tasks[:limit]:
        image = task.image_ref.replace("\\", "/")
        relative = "../" + image if not image.startswith("..") else image
        rows.append(
            "<tr>"
            f"<td><a href='{html.escape(relative)}'><img src='{html.escape(relative)}' "
            "alt='generated schematic' width='280'></a></td>"
            f"<td>{html.escape(str(task.task_id))}</td>"
            f"<td>{html.escape(str(task.question_family))}</td>"
            f"<td>{html.escape(str(task.question))}</td>"
            f"<td>{html.escape(str(task.answer))}</td>"
            f"<td>{html.escape(str(task.provenance.get('graph_hash', ''))[:12])}</td>"
            "</tr>"
        )
    return "\n".join(rows)


def _metrics_rows(metrics: list[dict[str, Any]]) -> str:
    rows: list[str] = []
    for item in metrics:
        rows.append(
            "<tr>"
            f"<td>{html.escape(str(item.get('label')))}</td>"
            f"<td>{html.escape(str(item.get('model')))}</td>"
            f"<td>{item.get('denominators', {}).get('scored', 0)}</td>"
            f"<td>{_fmt(item.get('accuracy_scored'))}</td>"
            f"<td>{_fmt(item.get('macro_family_accuracy'))}</td>"
            f"<td>{item.get('state_counts', {}).get('abstain', 0)}</td>"
            f"<td>{item.get('state_counts', {}).get('invalid_response', 0)}</td>"
            f"<td>{item.get('state_counts', {}).get('request_error', 0)}</td>"
            f"<td>{item.get('total_estimated_cost_usd', 0)}</td>"
            "</tr>"
        )
    return "\n".join(rows)


def _fmt(value: object) -> str:
    if value is None:
        return "n/a"
    return f"{float(str(value)):.3f}"


def _family_rows(quota: dict[str, Any]) -> str:
    targets = quota.get("targets", {}) if isinstance(quota, dict) else {}
    achieved = quota.get("achieved", {}) if isinstance(quota, dict) else {}
    if not isinstance(targets, dict) or not isinstance(achieved, dict) or not targets:
        return "<tr><td colspan='4'>No balanced quota was configured for this run.</td></tr>"
    rows: list[str] = []
    for family in sorted(set(targets) | set(achieved)):
        target = int(targets.get(family, 0))
        actual = int(achieved.get(family, 0))
        met = "yes" if actual >= target else "no"
        rows.append(
            "<tr>"
            f"<td>{html.escape(str(family))}</td>"
            f"<td>{target}</td><td>{actual}</td><td>{met}</td>"
            "</tr>"
        )
    return "\n".join(rows)


def _pair_details(eval_dirs: list[Path]) -> tuple[str, dict[str, Any] | None]:
    """Read per-pair contract results from the first evaluation that saved them."""
    for eval_dir in eval_dirs:
        path = eval_dir / "pair_scores.jsonl"
        if not path.is_file():
            continue
        scores = [
            json.loads(line)
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        rows = [
            "<tr>"
            f"<td>{html.escape(str(item.get('pair_id', '')))}</td>"
            f"<td>{html.escape(str(item.get('pair_type', '')))}</td>"
            f"<td>{html.escape(str(item.get('expected_relation', '')))}</td>"
            f"<td>{html.escape(str(item.get('predicted_relation', '')))}</td>"
            f"<td>{'yes' if item.get('both_correct') else 'no'}</td>"
            f"<td>{'yes' if item.get('pair_correct') else 'no'}</td>"
            "</tr>"
            for item in scores
        ]
        metrics_path = eval_dir / "pair_metrics.json"
        metrics = (
            json.loads(metrics_path.read_text(encoding="utf-8")) if metrics_path.is_file() else None
        )
        if rows:
            return "\n".join(rows), metrics
    return "<tr><td colspan='6'>No pair scoring artifacts found.</td></tr>", None


_UNTESTED_CLAIMS = (
    "No human visual sign-off of rendered diagrams has been recorded.",
    "No live provider model was called.",
    "No independent machine-vision proof of rendered geometry exists; automated SVG/PNG checks are structural only.",
    "No ISO, ISA or DEXPI standard compliance, process-safety or industrial-deployment claim is made.",
    "Difficulty factors are a structural proxy derived from the synthetic graph, not calibrated human or model difficulty.",
)


def _difficulty_proxy(tasks: list[Any]) -> dict[str, Any]:
    """Describe the oracle factor distribution as a structural proxy only."""
    factors: dict[str, list[int]] = {}
    for task in tasks:
        for key, value in task.difficulty.items():
            if isinstance(value, int):
                factors.setdefault(key, []).append(value)
    summary = {
        key: {
            "min": min(values),
            "max": max(values),
            "mean": round(sum(values) / len(values), 3),
        }
        for key, values in sorted(factors.items())
        if values
    }
    return {
        "claim": "structural difficulty proxy from graph and question features",
        "not_calibrated_human_or_model_difficulty": True,
        "factors": summary,
    }


def build_report(run_dir: Path, *, eval_dirs: list[Path], out_dir: Path | None = None) -> Path:
    """Create report/index.html plus machine-readable summaries."""
    report_dir = out_dir or (run_dir / "report")
    report_dir.mkdir(parents=True, exist_ok=True)
    manifest = load_manifest(run_dir)
    tasks = load_tasks(run_dir)
    metrics_list = _load_metrics(eval_dirs)
    counts = manifest.get("counts", {})
    diversity = manifest.get("diversity", {})
    environment = manifest.get("environment", {})
    quota = manifest.get("family_quota", {})
    family_html = _family_rows(quota)
    pair_html, pair_metrics = _pair_details(eval_dirs)
    shortcut = screen_shortcuts([*tasks, *load_pair_tasks(run_dir)])
    difficulty_proxy = _difficulty_proxy(tasks)
    difficulty_rows = "\n".join(
        f"<tr><td>{html.escape(key)}</td><td>{item['min']}</td><td>{item['max']}</td>"
        f"<td>{item['mean']}</td></tr>"
        for key, item in difficulty_proxy["factors"].items()
    )
    shortcut_rows = (
        "\n".join(
            f"<tr><td>{html.escape(str(item['code']))}</td>"
            f"<td>{html.escape(str(item['task_id']))}</td>"
            f"<td>{html.escape(str(item['detail']))}</td></tr>"
            for item in shortcut["findings"]
        )
        or "<tr><td colspan='3'>No shortcut flags detected.</td></tr>"
    )
    validation_path = run_dir / "validation_report.json"
    validation_ok = None
    if validation_path.is_file():
        validation_ok = bool(json.loads(validation_path.read_text(encoding="utf-8")).get("ok"))
    validation_text = "not run" if validation_ok is None else ("pass" if validation_ok else "fail")

    metrics_html = _metrics_rows(metrics_list)
    if not metrics_html:
        metrics_html = "<tr><td colspan='9'>No evaluation artifacts found.</td></tr>"
    labels = sorted({str(item.get("label", "")) for item in metrics_list})
    is_mock_only = bool(labels) and labels == ["MOCK"]
    real_models = sorted(
        {
            str(item.get("model"))
            for item in metrics_list
            if item.get("label") in {"LOCAL", "LIVE"} and item.get("model")
        }
    )
    if is_mock_only:
        evaluation_banner = (
            "<strong>MOCK DATA / OFFLINE DEMO.</strong> No real multimodal models were "
            "evaluated in this run. Mock labels below are deterministic fake responses "
            "used only to exercise the scoring pipeline."
        )
    elif real_models:
        evaluation_banner = (
            "<strong>REAL MODEL INFERENCE.</strong> Evaluation rows are individually "
            "labeled LOCAL or LIVE; inspect model-specific evidence and sample sizes."
        )
    else:
        evaluation_banner = "<strong>NO MODEL EVALUATION ARTIFACTS.</strong>"
    untested_claims = list(_UNTESTED_CLAIMS)
    if not real_models:
        untested_claims.insert(1, "No real multimodal model was evaluated in this run.")
    else:
        untested_claims.insert(
            1, "No remote paid-provider evaluation was performed unless a row is labeled LIVE."
        )
    if any(item.get("label") == "MOCK" for item in metrics_list):
        untested_claims.append("MOCK scores are deterministic pipeline checks, not model results.")

    body = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>PIDFactory benchmark report</title>
<style>
body {{ font-family: system-ui, sans-serif; margin: 2rem; color: #0f172a; }}
.banner {{ background: #fef3c7; border: 1px solid #f59e0b; padding: 1rem; border-radius: 6px; }}
table {{ border-collapse: collapse; margin: 1rem 0; width: 100%; }}
th, td {{ border: 1px solid #cbd5e1; padding: 0.4rem; text-align: left; vertical-align: top; }}
th {{ background: #f1f5f9; }}
code {{ background: #f1f5f9; padding: 0.1rem 0.3rem; }}
.small {{ font-size: 0.85rem; color: #475569; }}
</style>
</head>
<body>
<h1>PIDFactory visual benchmark report</h1>
<div class="banner">
{evaluation_banner}
</div>
<h2>Run summary</h2>
<ul>
<li>Generator version: <code>{html.escape(str(manifest.get("generator_version")))}</code></li>
<li>Attempts: {counts.get("attempts", 0)} / max {counts.get("max_attempts", 0)}</li>
<li>Accepted: {counts.get("accepted", 0)}; rejected: {counts.get("rejected", 0)}</li>
<li>Distinct graphs: {diversity.get("distinct_graphs", 0)}; families: {diversity.get("distinct_question_families", 0)}; patterns: {diversity.get("distinct_patterns", 0)}</li>
<li>Tag-distinct: {diversity.get("tag_distinct_graph_count", 0)}; typed-topology-distinct: {diversity.get("topology_distinct_graph_count", 0)}</li>
<li>Saved-run validation: <code>{validation_text}</code></li>
<li>Semantic hash: <code>{manifest.get("canonical", {}).get("semantic_hash", "")}</code></li>
<li>Python: {html.escape(str(environment.get("python", "")))}; platform: {html.escape(str(environment.get("platform", "")))}</li>
</ul>
<h2>Question family quota</h2>
<table><tr><th>Family</th><th>Target</th><th>Achieved</th><th>Met</th></tr>
{family_html}
</table>
<h2>Rejection reasons</h2>
<table><tr><th>Code</th><th>Count</th></tr>
{"".join(f"<tr><td><code>{html.escape(str(code))}</code></td><td>{number}</td></tr>" for code, number in sorted(counts.get("reject_reason_counts", {}).items()))}
</table>
<h2>Evaluation (each row is labeled by execution mode)</h2>
<table>
<tr><th>Label</th><th>Model</th><th>Scored</th><th>Accuracy</th><th>Macro family</th><th>Abstain</th><th>Invalid</th><th>Request error</th><th>Cost USD</th></tr>
{metrics_html}
</table>
<h2>Paired scoring contract</h2>
<p class="small">Layout pairs require an equal answer; topology counterfactuals require a different answer.</p>
<table>
<tr><th>Pair</th><th>Type</th><th>Expected</th><th>Predicted</th><th>Both correct</th><th>Strict pair correct</th></tr>
{pair_html}
</table>
<ul>
<li>Pairs scored: {pair_metrics.get("pairs_total", 0) if pair_metrics else 0}</li>
<li>Relation accuracy: {_fmt(pair_metrics.get("relation_accuracy")) if pair_metrics else "n/a"}</li>
<li>Strict pair accuracy: {_fmt(pair_metrics.get("strict_pair_accuracy")) if pair_metrics else "n/a"}</li>
</ul>
<h2>Difficulty proxy and shortcut screen</h2>
<p class="small">Difficulty values are a structural proxy computed from the synthetic
graph and question demands. They are not calibrated human or model difficulty.
The no-image screen covers main tasks and scored pair variants and is necessary but not
sufficient evidence that visual reasoning is required.</p>
<table>
<tr><th>Factor</th><th>Min</th><th>Max</th><th>Mean</th></tr>
{difficulty_rows}
</table>
<table>
<tr><th>Shortcut flag</th><th>Task</th><th>Detail</th></tr>
{shortcut_rows}
</table>
<h2>Example gallery</h2>
<table>
<tr><th>Image</th><th>Task</th><th>Family</th><th>Question</th><th>Reference</th><th>Graph hash</th></tr>
{_gallery_rows(run_dir, tasks)}
</table>
<h2>Scope and limitations</h2>
<p>
These drawings are original synthetic schematics for visual-reasoning benchmarking.
They are <strong>not</strong> engineering designs, and no claim of industrial safety,
standard certification, or operational validity is made. Line styles, glyphs and
legend are project-owned conventions. Signal lines never create process paths.
Automated geometry checks cannot certify human legibility; manual visual audit of
representative images is still required. Mock scores are pipeline checks, not model results.
</p>
<h3>Untested / unimplemented claims</h3>
<ul>
{"".join(f"<li>{html.escape(claim)}</li>" for claim in untested_claims)}
</ul>
<p class="small">Report generated locally from saved artifacts; no network access or credentials are used.</p>
</body>
</html>
"""
    (report_dir / "index.html").write_text(body, encoding="utf-8")

    summary = {
        "label": labels[0] if len(labels) == 1 else "MIXED" if labels else "NONE",
        "manifest_counts": counts,
        "diversity": diversity,
        "family_quota": quota,
        "saved_run_validation_ok": validation_ok,
        "pair_metrics": pair_metrics,
        "difficulty_proxy": difficulty_proxy,
        "shortcut_screen": shortcut,
        "untested_or_unimplemented_claims": untested_claims,
        "metrics": metrics_list,
        "tasks": [
            {
                "task_id": task.task_id,
                "image_ref": task.image_ref,
                "question_family": task.question_family,
                "answer": task.answer,
                "graph_hash": task.provenance.get("graph_hash"),
            }
            for task in tasks
        ],
        "real_models_evaluated": len(real_models),
        "real_model_names": real_models,
    }
    (report_dir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, sort_keys=True, indent=2),
        encoding="utf-8",
    )
    with (report_dir / "tasks.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["task_id", "image_ref", "question_family", "answer", "graph_hash"])
        for task in tasks:
            writer.writerow(
                [
                    task.task_id,
                    task.image_ref,
                    task.question_family,
                    task.answer,
                    task.provenance.get("graph_hash"),
                ]
            )

    if not tasks:
        raise ValidationError("empty_report", "Run contains no accepted tasks.")
    return report_dir / "index.html"
