"""Reproducible offline image-review pack generation.

The pack contains a human-readable contact sheet, objective Pillow raster
measurements, and an explicit pending-signoff record. It is evidence that images
were prepared for review, *not* evidence that a human or model approved them.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageStat

from pidfactory.canonical import sha256_hex
from pidfactory.config import GeneratorConfig
from pidfactory.domain.schema import DiagramGraph
from pidfactory.layout.routing import build_geometry

_IMAGE_EXTENSIONS = frozenset({".png"})
_THUMB_WIDTH = 360
_THUMB_HEIGHT = 225
_CELL_PADDING = 14
_CELL_LABEL_HEIGHT = 44
_DARK_PIXEL = 160
_WHITE_PIXEL = 245


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    records: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            value = json.loads(line)
            if isinstance(value, dict):
                records.append(value)
    return records


def _safe_image_path(run: Path, image_ref: str) -> Path:
    if not isinstance(image_ref, str) or not image_ref:
        raise ValueError("image_ref must be a non-empty string")
    root = run.resolve()
    candidate = (root / image_ref).resolve()
    if root not in candidate.parents or candidate.suffix.lower() not in _IMAGE_EXTENSIONS:
        raise ValueError(f"unsafe image_ref: {image_ref}")
    if not candidate.is_file() or candidate.is_symlink():
        raise ValueError(f"image_ref is not a regular file: {image_ref}")
    return candidate


def _record_entries(run: Path) -> list[tuple[str, str, str]]:
    """Return ``(task_id, diagram_id, image_ref)`` for main and pair images."""
    entries: list[tuple[str, str, str]] = []
    for path in (run / "tasks.jsonl", run / "pairs.jsonl"):
        for record in _read_jsonl(path):
            task_id = str(record.get("task_id", ""))
            diagram_id = str(record.get("diagram_id", ""))
            image_ref = str(record.get("image_ref", ""))
            if task_id and diagram_id and image_ref:
                entries.append((task_id, diagram_id, image_ref))
    unique: dict[tuple[str, str, str], None] = {}
    for entry in entries:
        unique[entry] = None
    return sorted(unique)


def _label_boxes(
    run: Path, config: GeneratorConfig, diagram_id: str
) -> list[tuple[str, float, float, float, float]]:
    graph_path = run / "graphs" / f"{diagram_id}.json"
    if not graph_path.is_file():
        return []
    try:
        graph = DiagramGraph.model_validate(json.loads(graph_path.read_text(encoding="utf-8")))
        geometry = build_geometry(
            graph,
            svg_width=config.svg_width,
            svg_height=config.svg_height,
            font_size=config.font_size,
            layout_key=graph.layout_key,
        )
    except (OSError, ValueError, KeyError):
        return []
    scale_x = config.image_width / config.svg_width
    scale_y = config.image_height / config.svg_height
    return [
        (
            label.owner_id,
            label.rect.x * scale_x,
            label.rect.y * scale_y,
            label.rect.width * scale_x,
            label.rect.height * scale_y,
        )
        for label in geometry.labels
    ]


def _gray_pixels(image: Image.Image) -> list[int]:
    """Read grayscale pixels without Pillow's deprecated ``getdata``."""
    flattened = getattr(image, "get_flattened_data", None)
    if callable(flattened):
        return list(flattened())
    return list(image.getdata())  # pragma: no cover - older Pillow fallback


def _image_metrics(image: Image.Image) -> dict[str, Any]:
    rgb = image.convert("RGB")
    gray = rgb.convert("L")
    histogram = gray.histogram()
    total = max(1, sum(histogram))
    dark = sum(histogram[: _DARK_PIXEL + 1]) / total
    white = sum(histogram[_WHITE_PIXEL:]) / total
    pixels = _gray_pixels(gray)
    width, height = gray.size
    horizontal_runs = 0
    vertical_runs = 0
    for y in range(height):
        row = pixels[y * width : (y + 1) * width]
        horizontal_runs += sum(
            1 for index in range(1, len(row)) if row[index - 1] >= _DARK_PIXEL > row[index]
        )
    for x in range(width):
        column = pixels[x::width]
        vertical_runs += sum(
            1 for index in range(1, len(column)) if column[index - 1] >= _DARK_PIXEL > column[index]
        )
    return {
        "width": width,
        "height": height,
        "unique_gray_levels": sum(1 for count in histogram if count),
        "dark_ink_fraction": round(dark, 6),
        "near_white_fraction": round(white, 6),
        "dark_horizontal_runs": horizontal_runs,
        "dark_vertical_runs": vertical_runs,
    }


def _label_metrics(
    image: Image.Image,
    boxes: list[tuple[str, float, float, float, float]],
) -> dict[str, Any]:
    gray = image.convert("L")
    measurements: list[dict[str, Any]] = []
    for owner_id, x, y, width, height in boxes:
        left = max(0, math.floor(x))
        top = max(0, math.floor(y))
        right = min(gray.width, math.ceil(x + width))
        bottom = min(gray.height, math.ceil(y + height))
        if right <= left or bottom <= top:
            measurements.append(
                {"owner_id": owner_id, "clipped": True, "local_stddev": 0.0, "ink_fraction": 0.0}
            )
            continue
        crop = gray.crop((left, top, right, bottom))
        crop_pixels = _gray_pixels(crop)
        ink_fraction = sum(1 for value in crop_pixels if value <= _DARK_PIXEL) / max(
            1, len(crop_pixels)
        )
        measurements.append(
            {
                "owner_id": owner_id,
                "clipped": False,
                "local_stddev": round(ImageStat.Stat(crop).stddev[0], 4),
                "ink_fraction": round(ink_fraction, 6),
            }
        )
    return {
        "labels_measured": len(measurements),
        "clipped_labels": sum(1 for item in measurements if item["clipped"]),
        "low_contrast_labels": sum(
            1 for item in measurements if not item["clipped"] and item["local_stddev"] < 2.0
        ),
        "lowest_label_stddev": min(
            (item["local_stddev"] for item in measurements if not item["clipped"]),
            default=0.0,
        ),
        "labels": measurements,
    }


def _write_review_markdown(out: Path, summaries: list[dict[str, Any]]) -> None:
    lines = [
        "# Manual visual review pack",
        "",
        "**HUMAN_SIGNOFF: PENDING**",
        "",
        "This pack was generated offline. The contact sheet and raster measurements",
        "are objective preparation evidence only. No human approval, process-safety",
        "certification, or model-quality conclusion is asserted here.",
        "",
        "Review each thumbnail at its native PNG as well:",
        "",
        "- Are component glyphs distinct and correctly placed?",
        "- Do solid, dotted, and dashed lines remain distinguishable?",
        "- Are filled junction dots visually distinct from open crossing markers?",
        "- Is every tag readable and free of pipe or glyph occlusion?",
        "- Does the displayed diagram appear to answer the recorded question?",
        "",
        "| Task | Diagram | Image | Dark ink | Low-contrast labels |",
        "| --- | --- | --- | ---: | ---: |",
    ]
    for item in summaries:
        lines.append(
            f"| `{item['task_id']}` | `{item['diagram_id']}` | `{item['image_ref']}` | "
            f"{item['pixels']['dark_ink_fraction']:.3f} | "
            f"{item['labels']['low_contrast_labels']} |"
        )
    lines.extend(
        [
            "",
            "After review, record a separate signed note outside this generated pack.",
            "Do not edit this file to claim sign-off.",
            "",
        ]
    )
    (out / "REVIEW.md").write_text("\n".join(lines), encoding="utf-8")


def build_review_pack(run: Path, out: Path | None = None) -> dict[str, Any]:
    """Create a deterministic contact sheet and pixel evidence pack for *run*.

    The run's saved files are read-only inputs. The output defaults to
    ``run/review_pack`` and never modifies tasks, images, graphs, or manifests.
    """
    run = run.resolve()
    if not run.is_dir():
        raise ValueError(f"run directory does not exist: {run}")
    target = (out or (run / "review_pack")).resolve()
    target.mkdir(parents=True, exist_ok=True)

    manifest = json.loads((run / "manifest.json").read_text(encoding="utf-8"))
    config = GeneratorConfig.model_validate(manifest["config"])
    entries = _record_entries(run)
    if not entries:
        raise ValueError("run has no task images to review")

    summaries: list[dict[str, Any]] = []
    thumbnails: list[tuple[str, str, Image.Image]] = []
    for task_id, diagram_id, image_ref in entries:
        image_path = _safe_image_path(run, image_ref)
        with Image.open(image_path) as source:
            image = source.convert("RGB")
        metrics = _image_metrics(image)
        labels = _label_metrics(image, _label_boxes(run, config, diagram_id))
        summaries.append(
            {
                "task_id": task_id,
                "diagram_id": diagram_id,
                "image_ref": image_ref,
                "image_sha256": sha256_hex(image_path.read_bytes()),
                "pixels": metrics,
                "labels": labels,
            }
        )
        thumb = image.copy()
        thumb.thumbnail((_THUMB_WIDTH, _THUMB_HEIGHT), Image.Resampling.LANCZOS)
        thumbnails.append((task_id, diagram_id, thumb))

    columns = min(3, len(thumbnails))
    rows = math.ceil(len(thumbnails) / columns)
    cell_width = _THUMB_WIDTH + 2 * _CELL_PADDING
    cell_height = _THUMB_HEIGHT + _CELL_PADDING + _CELL_LABEL_HEIGHT + _CELL_PADDING
    sheet = Image.new(
        "RGB",
        (columns * cell_width + _CELL_PADDING, rows * cell_height + _CELL_PADDING),
        "#f8fafc",
    )
    draw = ImageDraw.Draw(sheet)
    for index, (task_id, diagram_id, thumb) in enumerate(thumbnails):
        column, row = index % columns, index // columns
        left = _CELL_PADDING + column * cell_width
        top = _CELL_PADDING + row * cell_height
        sheet.paste(thumb, (left, top))
        draw.text(
            (left, top + _THUMB_HEIGHT + 4),
            f"{diagram_id}\n{task_id}",
            fill="#0f172a",
        )
    sheet_path = target / "contact_sheet.png"
    sheet.save(sheet_path)

    payload: dict[str, Any] = {
        "schema_version": "1.0",
        "human_signoff": "PENDING",
        "claim": "objective offline raster measurements; no human approval asserted",
        "input_run": run.name,
        "images": summaries,
        "aggregate": {
            "images": len(summaries),
            "clipped_labels": sum(item["labels"]["clipped_labels"] for item in summaries),
            "low_contrast_labels": sum(item["labels"]["low_contrast_labels"] for item in summaries),
            "labels_measured": sum(item["labels"]["labels_measured"] for item in summaries),
        },
        "contact_sheet": {
            "path": "contact_sheet.png",
            "sha256": sha256_hex(sheet_path.read_bytes()),
            "width": sheet.width,
            "height": sheet.height,
        },
    }
    pixel_path = target / "pixel_analysis.json"
    pixel_path.write_bytes(
        json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2).encode("utf-8")
    )
    _write_review_markdown(target, summaries)

    manifest_payload = {
        "schema_version": "1.0",
        "human_signoff": "PENDING",
        "artifacts": {
            "contact_sheet.png": sha256_hex(sheet_path.read_bytes()),
            "pixel_analysis.json": sha256_hex(pixel_path.read_bytes()),
            "REVIEW.md": sha256_hex((target / "REVIEW.md").read_bytes()),
        },
    }
    (target / "review_pack.json").write_bytes(
        json.dumps(manifest_payload, ensure_ascii=False, sort_keys=True, indent=2).encode("utf-8")
    )
    return payload


__all__ = ["build_review_pack"]
