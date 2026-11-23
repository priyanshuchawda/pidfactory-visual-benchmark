"""Adversarial saved-run tests: verify actual persisted bytes, not regenerated ones.

Each test copies a real generated run, applies one targeted tamper, and asserts
that ``verify_run`` fails with a named machine-readable code. No test merely
checks that a mock was called.
"""

from __future__ import annotations

import json
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import pytest
from PIL import Image

from pidfactory.config import load_config
from pidfactory.runverifier import verify_run
from pidfactory.tasks import generate_run

ET.register_namespace("", "http://www.w3.org/2000/svg")


def _generate_run(tmp_path: Path, *, count: int = 4) -> Path:
    out = tmp_path / "run"
    config = load_config(seed=42, count=count, max_attempts=120, output_dir=str(out))
    generate_run(config, out)
    return out


def _copy_run(source: Path, tmp_path: Path, name: str) -> Path:
    target = tmp_path / name
    shutil.copytree(source, target)
    return target


def _codes(run: Path) -> set[str]:
    result = verify_run(run)
    assert not result.ok, "tampered run must not verify"
    return {failure.code for failure in result.failures}


def _write_tasks(run: Path, records: list[dict[str, Any]]) -> None:
    (run / "tasks.jsonl").write_text(
        "".join(
            json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n" for record in records
        ),
        encoding="utf-8",
    )


def _read_tasks(run: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in (run / "tasks.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _first_svg(run: Path) -> Path:
    return sorted((run / "diagrams").glob("*.svg"))[0]


def _valve_component_id(run: Path, diagram_id: str) -> str:
    graph = json.loads((run / "graphs" / f"{diagram_id}.json").read_text(encoding="utf-8"))
    for component in graph["components"]:
        if component["type"] in {"valve", "control_valve"}:
            return str(component["id"])
    raise AssertionError(f"no valve in graph {diagram_id}")


def test_generated_run_verifies_clean(tmp_path: Path) -> None:
    run = _generate_run(tmp_path)
    result = verify_run(run)
    assert result.ok, [failure.to_dict() for failure in result.failures]
    assert result.tasks_checked >= 4
    assert result.pairs_checked >= 1


def test_flipped_png_pixel_fails(tmp_path: Path) -> None:
    run = _generate_run(tmp_path)
    tampered = _copy_run(run, tmp_path, "flip")
    png_path = sorted((tampered / "diagrams").glob("*.png"))[0]
    with Image.open(png_path) as image:
        rgb = image.convert("RGB")
        pixel = (image.width // 2, image.height // 2)
        before = rgb.getpixel(pixel)
        rgb.putpixel(pixel, tuple(255 - value for value in before[:3]))
        rgb.save(png_path)
    codes = _codes(tampered)
    assert "png_hash_mismatch" in codes


def test_altered_svg_path_endpoint_fails(tmp_path: Path) -> None:
    run = _generate_run(tmp_path)
    tampered = _copy_run(run, tmp_path, "path")
    svg_path = _first_svg(tampered)
    root = ET.fromstring(svg_path.read_text(encoding="utf-8"))
    for element in root.iter():
        if element.get("data-role") == "edge":
            points = element.get("points", "").split()
            if len(points) >= 2:
                x, y = points[0].split(",")
                points[0] = f"{float(x) + 12:g},{float(y) + 9:g}"
                element.set("points", " ".join(points))
                break
    else:
        raise AssertionError("no saved edge polyline")
    svg_path.write_text(ET.tostring(root, encoding="unicode"), encoding="utf-8")
    codes = _codes(tampered)
    assert codes & {"svg_hash_mismatch", "svg_endpoint_mismatch"}


def test_deleted_valve_glyph_fails(tmp_path: Path) -> None:
    run = _generate_run(tmp_path, count=8)
    tampered = _copy_run(run, tmp_path, "glyph")
    svg_path = _first_svg(tampered)
    diagram_id = svg_path.stem
    valve_id = _valve_component_id(tampered, diagram_id)
    root = ET.fromstring(svg_path.read_text(encoding="utf-8"))
    for child in list(root):
        if child.get("data-role") == "glyph" and child.get("data-id") == valve_id:
            root.remove(child)
            break
    else:
        raise AssertionError(f"glyph {valve_id} not found in {diagram_id}")
    svg_path.write_text(ET.tostring(root, encoding="unicode"), encoding="utf-8")
    codes = _codes(tampered)
    assert "svg_structure_invalid" in codes


def test_replaced_displayed_tag_fails(tmp_path: Path) -> None:
    run = _generate_run(tmp_path)
    tampered = _copy_run(run, tmp_path, "tag")
    svg_path = _first_svg(tampered)
    root = ET.fromstring(svg_path.read_text(encoding="utf-8"))
    for element in root.iter():
        if element.get("data-role") == "label" and (element.text or "").strip():
            element.text = "TAG-FORGED"
            break
    else:
        raise AssertionError("no saved label")
    svg_path.write_text(ET.tostring(root, encoding="unicode"), encoding="utf-8")
    codes = _codes(tampered)
    assert codes & {"missing_svg_text", "svg_hash_mismatch"}


def test_deleted_junction_marker_fails(tmp_path: Path) -> None:
    run = _generate_run(tmp_path, count=6)
    tampered = _copy_run(run, tmp_path, "junction")
    candidates = sorted((tampered / "diagrams").glob("*.svg"))
    changed = False
    for svg_path in candidates:
        root = ET.fromstring(svg_path.read_text(encoding="utf-8"))
        for child in list(root):
            if child.get("data-role") == "junction":
                root.remove(child)
                svg_path.write_text(ET.tostring(root, encoding="unicode"), encoding="utf-8")
                changed = True
                break
        if changed:
            break
    assert changed, "no saved junction marker in generated run"
    codes = _codes(tampered)
    assert "svg_structure_invalid" in codes


def test_changed_saved_oracle_answer_fails(tmp_path: Path) -> None:
    run = _generate_run(tmp_path)
    tampered = _copy_run(run, tmp_path, "answer")
    records = _read_tasks(tampered)
    original = records[0]
    original["answer"] = "PT-FORGED" if original["answer_type"] == "tag" else not original["answer"]
    original["accepted_answers"] = [original["answer"]]
    _write_tasks(tampered, records)
    codes = _codes(tampered)
    assert "oracle_mismatch" in codes


def test_corrupted_paired_variant_fails(tmp_path: Path) -> None:
    run = _generate_run(tmp_path, count=3)
    tampered = _copy_run(run, tmp_path, "pair")
    pair_graphs = sorted((tampered / "pairs").glob("*.svg"))
    assert pair_graphs, "expected pair variants"
    svg_path = pair_graphs[0]
    root = ET.fromstring(svg_path.read_text(encoding="utf-8"))
    for child in list(root):
        if child.get("data-role") == "glyph":
            root.remove(child)
            break
    else:
        raise AssertionError("no glyph in paired variant")
    svg_path.write_text(ET.tostring(root, encoding="unicode"), encoding="utf-8")
    codes = _codes(tampered)
    assert "svg_structure_invalid" in codes
    assert any(
        task_id is not None for task_id in (f.task_id for f in verify_run(tampered).failures)
    )


def test_path_traversal_image_ref_fails(tmp_path: Path) -> None:
    run = _generate_run(tmp_path)
    tampered = _copy_run(run, tmp_path, "traversal")
    records = _read_tasks(tampered)
    records[0]["image_ref"] = "../escaped.png"
    _write_tasks(tampered, records)
    codes = _codes(tampered)
    assert "unsafe_image_ref" in codes


def test_missing_evidence_fails(tmp_path: Path) -> None:
    run = _generate_run(tmp_path)
    tampered = _copy_run(run, tmp_path, "missing")
    sorted((tampered / "diagrams").glob("*.png"))[0].unlink()
    assert "artifact_missing" in _codes(tampered)


def test_manifest_tamper_fails(tmp_path: Path) -> None:
    run = _generate_run(tmp_path)
    tampered = _copy_run(run, tmp_path, "manifest")
    path = tampered / "manifest.json"
    manifest = json.loads(path.read_bytes().decode("utf-8"))
    manifest["counts"]["accepted"] += 1
    path.write_bytes(json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2).encode())
    assert "manifest_hash_mismatch" in _codes(tampered)


@pytest.mark.parametrize("role", ["glyph", "port", "edge", "junction"])
def test_missing_structured_id_fails(tmp_path: Path, role: str) -> None:
    run = _generate_run(tmp_path, count=6)
    tampered = _copy_run(run, tmp_path, f"missing-{role}")
    candidates = sorted((tampered / "diagrams").glob("*.svg"))
    changed = False
    for svg_path in candidates:
        root = ET.fromstring(svg_path.read_text(encoding="utf-8"))
        for element in root.iter():
            if element.get("data-role") == role:
                element.attrib.pop("data-id", None)
                svg_path.write_text(ET.tostring(root, encoding="unicode"), encoding="utf-8")
                changed = True
                break
        if changed:
            break
    assert changed
    codes = _codes(tampered)
    assert "svg_structure_invalid" in codes
