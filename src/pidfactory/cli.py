"""Typer CLI for offline generation, validation, evaluation, and reporting."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import typer
from rich.console import Console

from pidfactory.canonical import sha256_hex
from pidfactory.config import GENERATOR_VERSION, GeneratorConfig, load_config
from pidfactory.domain.grammar import compose_graph
from pidfactory.domain.schema import DiagramGraph, PatternId
from pidfactory.errors import PidfactoryError
from pidfactory.evaluate import (
    EvaluationResult,
    LiveProviderAdapter,
    MockAdapter,
    evaluate_tasks,
)
from pidfactory.oracle import question_spec_from_task
from pidfactory.pipeline import render_graph, validate_artifacts
from pidfactory.report import build_report
from pidfactory.tasks import generate_run, load_manifest, load_tasks
from pidfactory.validate import validate_task

app = typer.Typer(
    add_completion=False,
    no_args_is_help=True,
    help="Deterministic, graph-grounded P&ID visual benchmark factory (offline by default).",
)
console = Console()


def _fail(exc: PidfactoryError) -> None:
    console.print_json(json.dumps(exc.to_dict(), ensure_ascii=False))
    raise typer.Exit(exc.exit_code)


@app.command()
def doctor() -> None:
    """Inspect the local environment without contacting any remote service."""
    try:
        import cairosvg
        import networkx
        import PIL
        import pydantic
        import svgwrite
        import yaml

        versions = {
            "python": sys.version.split()[0],
            "pidfactory": GENERATOR_VERSION,
            "cairosvg": getattr(cairosvg, "__version__", "unknown"),
            "networkx": networkx.__version__,
            "pillow": PIL.__version__,
            "pydantic": pydantic.__version__,
            "svgwrite": svgwrite.__version__,
            "pyyaml": yaml.__version__,
        }
        tiny_svg = (
            "<svg xmlns='http://www.w3.org/2000/svg' width='40' height='40'>"
            "<rect width='40' height='40' fill='white'/>"
            "<circle cx='20' cy='20' r='8' fill='black'/></svg>"
        )
        png = cairosvg.svg2png(bytestring=tiny_svg.encode(), output_width=40, output_height=40)
        cairo_ok = png[:8] == b"\x89PNG\r\n\x1a\n"
        console.print("[bold]PIDFactory doctor[/bold]")
        for name, value in versions.items():
            console.print(f"  {name}: {value}")
        console.print(f"  cairo_png_smoke: {'ok' if cairo_ok else 'FAILED'}")
        console.print(f"  font_files: {_font_hint()}")
        console.print("  network_access: not used")
        console.print(
            "[green]Offline suitability: PASS[/green]"
            if cairo_ok
            else "[red]Offline suitability: FAIL[/red]"
        )
        if not cairo_ok:
            raise typer.Exit(1)
    except PidfactoryError as exc:
        _fail(exc)


def _font_hint() -> str:
    candidates = [
        Path("C:/Windows/Fonts/arial.ttf"),
        Path("C:/Windows/Fonts/segoeui.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    ]
    found = [str(path) for path in candidates if path.is_file()]
    return ", ".join(found[:2]) if found else "system default (verify visually)"


@app.command()
def generate(
    config: Path | None = typer.Option(None, "--config", help="YAML/JSON/TOML config file."),
    seed: int = typer.Option(42, "--seed", min=0),
    count: int = typer.Option(10, "--count", min=1),
    out: Path = typer.Option(Path("runs/sample"), "--out"),
    max_attempts: int | None = typer.Option(None, "--max-attempts", min=1),
) -> None:
    """Generate diagrams, tasks, oracle answers, and validation reports."""
    try:
        cfg = load_config(
            config, seed=seed, count=count, max_attempts=max_attempts, output_dir=str(out)
        )
        result = generate_run(cfg, out)
        console.print(
            f"Generated {result.manifest['counts']['accepted']} accepted tasks "
            f"in {result.manifest['counts']['attempts']} attempts -> {out}"
        )
    except PidfactoryError as exc:
        _fail(exc)
    except (OSError, ValueError) as exc:
        _fail(PidfactoryError("config_or_io_failed", str(exc), {"detail": type(exc).__name__}))


@app.command()
def validate(run: Path = typer.Option(Path("runs/sample"), "--run")) -> None:
    """Independently rerun all validators on a saved run."""
    try:
        manifest = load_manifest(run)
        cfg = GeneratorConfig.model_validate(manifest["config"])
        tasks = load_tasks(run)
        failures: list[dict[str, Any]] = []
        checked = 0
        for task in tasks:
            graph_path = run / "graphs" / f"{task.diagram_id}.json"
            if not graph_path.is_file():
                failures.append({"task_id": task.task_id, "code": "graph_missing"})
                continue
            graph = DiagramGraph.model_validate(json.loads(graph_path.read_text(encoding="utf-8")))
            spec = question_spec_from_task(task)
            artifacts = render_graph(
                graph,
                svg_width=cfg.svg_width,
                svg_height=cfg.svg_height,
                font_size=cfg.font_size,
                png_width=cfg.image_width,
                png_height=cfg.image_height,
            )
            svg_path = run / "diagrams" / f"{task.diagram_id}.svg"
            png_path = run / "diagrams" / f"{task.diagram_id}.png"
            if not svg_path.is_file() or not png_path.is_file():
                failures.append({"task_id": task.task_id, "code": "artifact_missing"})
                continue
            saved_svg = svg_path.read_text(encoding="utf-8")
            saved_png = png_path.read_bytes()
            if saved_svg != artifacts.svg_text:
                failures.append({"task_id": task.task_id, "code": "svg_hash_mismatch"})
            if saved_png != artifacts.png_bytes:
                failures.append({"task_id": task.task_id, "code": "png_hash_mismatch"})
            reports = validate_artifacts(
                artifacts,
                spec,
                png_width=cfg.image_width,
                png_height=cfg.image_height,
            )
            task_report = validate_task(
                task.to_dict(),
                spec=spec,
                image_ref=task.image_ref,
                seen_fingerprints=set(),
            )
            for layer_name, layer_report in reports.items():
                for code in layer_report.failed_codes():
                    failures.append({"task_id": task.task_id, "layer": layer_name, "code": code})
            for code in task_report.failed_codes():
                failures.append({"task_id": task.task_id, "layer": "task", "code": code})
            checked += 1

        report = {
            "run_dir_name": run.name,
            "tasks_checked": checked,
            "failures": failures,
            "ok": not failures,
            "semantic_hash_recomputed": sha256_hex(
                json.dumps(
                    sorted(task.semantic_hash() for task in tasks),
                    sort_keys=True,
                    separators=(",", ":"),
                ).encode("utf-8")
            ),
            "semantic_hash_manifest": manifest.get("canonical", {}).get("semantic_hash"),
        }
        if report["semantic_hash_recomputed"] != report["semantic_hash_manifest"]:
            failures.append({"code": "semantic_hash_mismatch"})
            report["failures"] = failures
            report["ok"] = False
        (run / "validation_report.json").write_text(
            json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2),
            encoding="utf-8",
        )
        if failures:
            console.print_json(data=report)
            raise typer.Exit(3)
        console.print(f"[green]VALIDATION PASS[/green] — {checked} tasks checked -> {run}")
    except PidfactoryError as exc:
        _fail(exc)


@app.command()
def inspect(
    run: Path = typer.Option(Path("runs/sample"), "--run"),
    task: str = typer.Option(..., "--task", help="Task ID to inspect."),
) -> None:
    """Print provenance and validation status for one task."""
    try:
        tasks = load_tasks(run)
        match = next((item for item in tasks if item.task_id == task), None)
        if match is None:
            raise PidfactoryError("task_not_found", f"No task with ID {task!r} in {run}.")
        manifest = load_manifest(run)
        spec = question_spec_from_task(match)
        console.print_json(
            data={
                "task": match.to_dict(),
                "oracle_program": spec.program,
                "oracle_arguments": spec.arguments,
                "pair_summary": [
                    pair
                    for pair in manifest.get("pairs", [])
                    if task in (pair.get("base_task_id"), pair.get("variant_task_id"))
                ],
            }
        )
    except PidfactoryError as exc:
        _fail(exc)


@app.command()
def evaluate(
    run: Path = typer.Option(Path("runs/sample"), "--run"),
    provider: str = typer.Option("mock", "--provider"),
    model: str = typer.Option("", "--model"),
    out: Path | None = typer.Option(None, "--out"),
    allow_network: bool = typer.Option(False, "--allow-network"),
    allow_spend: bool = typer.Option(False, "--allow-spend"),
    max_usd: float = typer.Option(0.0, "--max-usd", min=0.0),
    show_answers: bool = typer.Option(False, "--show-answers"),
) -> None:
    """Score tasks through the real pipeline; provider mock is the offline default."""
    try:
        tasks = load_tasks(run)
        eval_dir = out or (run / "evaluations" / provider)
        if provider == "mock":
            adapter: MockAdapter | LiveProviderAdapter = MockAdapter()
        else:
            adapter = LiveProviderAdapter(
                provider=provider,
                model=model,
                allow_network=allow_network,
                allow_spend=allow_spend,
                max_usd=max_usd,
            )
        result: EvaluationResult = evaluate_tasks(
            tasks,
            out_dir=eval_dir,
            adapter=adapter,
            run_dir=run,
            max_usd=max_usd,
        )
        console.print(
            f"Evaluation label={result.metrics['label']} model={result.metrics['model']} "
            f"scored={result.metrics['denominators']['scored']} "
            f"accuracy={result.metrics['accuracy_scored']} -> {eval_dir}"
        )
        if show_answers:
            console.print_json(data={"records": result.records})
    except PidfactoryError as exc:
        _fail(exc)


@app.command()
def report(
    run: Path = typer.Option(Path("runs/sample"), "--run"),
    out: Path | None = typer.Option(None, "--out"),
) -> None:
    """Create a local static HTML/JSON/CSV report."""
    try:
        eval_root = run / "evaluations"
        eval_dirs = (
            sorted(path for path in eval_root.iterdir() if path.is_dir())
            if eval_root.is_dir()
            else []
        )
        index = build_report(run, eval_dirs=eval_dirs, out_dir=out)
        console.print(f"Report written to {index}")
    except PidfactoryError as exc:
        _fail(exc)


@app.command()
def demo(
    offline: bool = typer.Option(True, "--offline/--no-offline"),
    seed: int = typer.Option(42, "--seed", min=0),
    out: Path = typer.Option(Path("runs/demo"), "--out"),
    count: int = typer.Option(12, "--count", min=1),
) -> None:
    """Run generation, validation, mock scoring, and reporting end to end."""
    if not offline:
        _fail(PidfactoryError("offline_only_demo", "The demo command is offline-only by design."))
    try:
        cfg = load_config(None, seed=seed, count=count, output_dir=str(out))
        result = generate_run(cfg, out)
        console.print(f"[cyan]Generation[/cyan] accepted={result.manifest['counts']['accepted']}")
        validate_impl(run=out)
        eval_dir = out / "evaluations" / "mock"
        evaluate_impl(run=out, out=eval_dir)
        build_report(out, eval_dirs=[eval_dir])
        console.print(f"[green]DEMO COMPLETE[/green] — offline, mock only -> {out}")
    except PidfactoryError as exc:
        _fail(exc)


@app.command(name="self-test")
def self_test() -> None:
    """Run targeted offline smoke, seed replay, and render checks."""
    try:
        from pidfactory.layout.routing import build_geometry
        from pidfactory.render import render_png, render_svg

        checked: list[str] = []
        for pattern in tuple(PatternId):
            graph = compose_graph(pattern, seed=42, attempt_index=0)
            geometry = build_geometry(graph, svg_width=1200, svg_height=750, font_size=14)
            svg1 = render_svg(graph, geometry, svg_width=1200, svg_height=750, font_size=14)
            graph2 = compose_graph(pattern, seed=42, attempt_index=0)
            geometry2 = build_geometry(graph2, svg_width=1200, svg_height=750, font_size=14)
            svg2 = render_svg(graph2, geometry2, svg_width=1200, svg_height=750, font_size=14)
            if svg1 != svg2:
                raise PidfactoryError("replay_failed", f"Seed replay mismatch for {pattern.value}.")
            png = render_png(svg1, width=1600, height=1000)
            if png[:8] != b"\x89PNG\r\n\x1a\n":
                raise PidfactoryError("render_failed", f"Invalid PNG for {pattern.value}.")
            checked.append(pattern.value)
        if importlib.util.find_spec("pytest") is None:
            console.print("[yellow]pytest not installed; smoke checks only[/yellow]")
        console.print(f"[green]SELF-TEST PASS[/green] — patterns: {', '.join(checked)}")
    except PidfactoryError as exc:
        _fail(exc)


def validate_impl(run: Path) -> dict[str, Any]:
    """Callable validation core reused by the CLI and demo."""
    manifest = load_manifest(run)
    cfg = GeneratorConfig.model_validate(manifest["config"])
    tasks = load_tasks(run)
    failures: list[dict[str, Any]] = []
    for task in tasks:
        graph_path = run / "graphs" / f"{task.diagram_id}.json"
        if not graph_path.is_file():
            failures.append({"task_id": task.task_id, "code": "graph_missing"})
            continue
        graph = DiagramGraph.model_validate(json.loads(graph_path.read_text(encoding="utf-8")))
        spec = question_spec_from_task(task)
        artifacts = render_graph(
            graph,
            svg_width=cfg.svg_width,
            svg_height=cfg.svg_height,
            font_size=cfg.font_size,
            png_width=cfg.image_width,
            png_height=cfg.image_height,
        )
        reports = validate_artifacts(
            artifacts, spec, png_width=cfg.image_width, png_height=cfg.image_height
        )
        for layer_name, layer_report in reports.items():
            failures.extend(
                {"task_id": task.task_id, "layer": layer_name, "code": code}
                for code in layer_report.failed_codes()
            )
    result: dict[str, Any] = {
        "tasks_checked": len(tasks),
        "failures": failures,
        "ok": not failures,
    }
    report = result
    (run / "validation_report.json").write_text(
        json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2),
        encoding="utf-8",
    )
    if failures:
        raise PidfactoryError(
            "validation_failed",
            "Demo validation found failures.",
            {"count": len(failures)},
            exit_code=3,
        )
    return report


def evaluate_impl(run: Path, out: Path) -> EvaluationResult:
    """Callable mock evaluation core reused by the CLI and demo."""
    return evaluate_tasks(
        load_tasks(run),
        out_dir=out,
        adapter=MockAdapter(),
        run_dir=run,
    )


def main() -> None:
    """Console entry point."""
    app()


__all__ = ["app", "main"]
