"""Local, static benchmark reports with explicit mock-data labeling."""

from __future__ import annotations

import csv
import html
import json
from pathlib import Path
from typing import Any

from pidfactory.errors import ValidationError
from pidfactory.tasks import load_manifest, load_tasks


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

    metrics_html = _metrics_rows(metrics_list)
    if not metrics_html:
        metrics_html = "<tr><td colspan='9'>No evaluation artifacts found.</td></tr>"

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
<strong>MOCK DATA / OFFLINE DEMO.</strong> No real multimodal models were evaluated in this run.
Mock labels below are deterministic fake responses used only to exercise the scoring pipeline.
</div>
<h2>Run summary</h2>
<ul>
<li>Generator version: <code>{html.escape(str(manifest.get("generator_version")))}</code></li>
<li>Attempts: {counts.get("attempts", 0)} / max {counts.get("max_attempts", 0)}</li>
<li>Accepted: {counts.get("accepted", 0)}; rejected: {counts.get("rejected", 0)}</li>
<li>Distinct graphs: {diversity.get("distinct_graphs", 0)}; families: {diversity.get("distinct_question_families", 0)}; patterns: {diversity.get("distinct_patterns", 0)}</li>
<li>Semantic hash: <code>{manifest.get("canonical", {}).get("semantic_hash", "")}</code></li>
<li>Python: {html.escape(str(environment.get("python", "")))}; platform: {html.escape(str(environment.get("platform", "")))}</li>
</ul>
<h2>Rejection reasons</h2>
<table><tr><th>Code</th><th>Count</th></tr>
{"".join(f"<tr><td><code>{html.escape(str(code))}</code></td><td>{number}</td></tr>" for code, number in sorted(counts.get("reject_reason_counts", {}).items()))}
</table>
<h2>Evaluation (all rows are MOCK unless explicitly labeled LIVE)</h2>
<table>
<tr><th>Label</th><th>Model</th><th>Scored</th><th>Accuracy</th><th>Macro family</th><th>Abstain</th><th>Invalid</th><th>Request error</th><th>Cost USD</th></tr>
{metrics_html}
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
representative images is still required. Mock scores are NOT model results.
</p>
<p class="small">Report generated locally from saved artifacts; no network access or credentials are used.</p>
</body>
</html>
"""
    (report_dir / "index.html").write_text(body, encoding="utf-8")

    summary = {
        "label": "MOCK"
        if metrics_list and all(item.get("label") == "MOCK" for item in metrics_list)
        else "MIXED",
        "manifest_counts": counts,
        "diversity": diversity,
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
        "real_models_evaluated": 0,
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
