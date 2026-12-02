#!/usr/bin/env python3
"""Build matched first/middle/last control-signal intervention families."""

from __future__ import annotations

import json
import random
import subprocess
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree as ET

from PIL import Image, ImageChops, ImageDraw

from pidfactory.domain.heterogeneous_interventions import make_control_signal_position_family
from pidfactory.domain.instrumentation_contract import (
    instrumentation_evidence_contract,
    instrumentation_strategy_predictions,
)
from pidfactory.domain.patterns import build_competing_instrumentation
from pidfactory.domain.schema import ComponentType, QuestionFamily
from pidfactory.oracle import generate_question
from pidfactory.pipeline import render_graph, validate_artifacts
from pidfactory.validate import validate_graph, validate_oracle
from pidfactory.visual_reconstruction import audit_svg_typed_graph, verify_svg_process_graph

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs/evidence/instrument_signal_families_v1"
SEEDS = (0, 1, 5, 8)


def _tag(element: ET.Element) -> str:
    return element.tag.rsplit("}", 1)[-1]


def _remove_signal_polylines(svg: str, allowed_label_tags: set[str]) -> str:
    root = ET.fromstring(svg)
    for element in tuple(root):
        is_signal = (
            _tag(element) == "polyline" and element.attrib.get("stroke", "").lower() == "#2563eb"
        )
        is_related_label = (
            _tag(element) == "text"
            and element.attrib.get("data-role") == "label"
            and (element.text or "").strip() in allowed_label_tags
        )
        if is_signal or is_related_label:
            root.remove(element)
    return ET.tostring(root, encoding="unicode")


def _signal_pixel_mask(
    svg_texts: tuple[str, ...], image_size: tuple[int, int], allowed_label_tags: set[str]
) -> Image.Image:
    width, height = image_size
    mask = Image.new("L", image_size, 0)
    draw = ImageDraw.Draw(mask)
    for svg in svg_texts:
        root = ET.fromstring(svg)
        view_box = [float(value) for value in root.attrib["viewBox"].replace(",", " ").split()]
        min_x, min_y, view_width, view_height = view_box
        scale_x, scale_y = width / view_width, height / view_height
        scale = max(scale_x, scale_y)
        for element in root:
            if (
                _tag(element) == "text"
                and element.attrib.get("data-role") == "label"
                and (element.text or "").strip() in allowed_label_tags
            ):
                x = (float(element.attrib["x"]) - min_x) * scale_x
                y = (float(element.attrib["y"]) - min_y) * scale_y
                width_estimate = len((element.text or "").strip()) * 11.0 * scale_x
                height_estimate = 30.0 * scale_y
                draw.rectangle(
                    (
                        round(x - width_estimate / 2),
                        round(y - height_estimate),
                        round(x + width_estimate / 2),
                        round(y + 5 * scale_y),
                    ),
                    fill=255,
                )
                continue
            if _tag(element) != "polyline" or element.attrib.get("stroke", "").lower() != "#2563eb":
                continue
            points = [
                tuple(float(coordinate) for coordinate in pair.split(","))
                for pair in element.attrib.get("points", "").split()
            ]
            pixels = [
                (round((x - min_x) * scale_x), round((y - min_y) * scale_y)) for x, y in points
            ]
            if len(pixels) >= 2:
                draw.line(pixels, fill=255, width=max(10, round(8 * scale)), joint="curve")
    return mask


def _pixel_diff_confined(
    first: bytes, second: bytes, svg_pair: tuple[str, str], allowed_label_tags: set[str]
) -> tuple[bool, int]:
    image_a = Image.open(BytesIO(first)).convert("RGB")
    image_b = Image.open(BytesIO(second)).convert("RGB")
    if image_a.size != image_b.size:
        return False, -1
    difference = ImageChops.difference(image_a, image_b).convert("L")
    count = sum(1 for value in difference.getdata() if value)
    allowed = _signal_pixel_mask(svg_pair, image_a.size, allowed_label_tags)
    outside = ImageChops.multiply(difference, ImageChops.invert(allowed))
    return outside.getbbox() is None, count


def build(output: Path = OUTPUT) -> dict[str, object]:
    if output.exists():
        raise FileExistsError(f"refusing to overwrite evidence: {output}")
    output.mkdir(parents=True)
    rows: list[dict[str, object]] = []
    topology_classes: set[str] = set()

    for family_index, seed in enumerate(SEEDS, start=1):
        graph = build_competing_instrumentation(8000 + family_index * 100, random.Random(seed))
        question = generate_question(
            graph,
            (QuestionFamily.INSTRUMENT,),
            seed=seed + 900,
            sample_index=family_index,
            grammar_profile="diagnostic_v3",
            allowed_programs=("route_instrument_control_valve",),
        )
        if question is None:
            raise RuntimeError(f"seed {seed} has no middle-valve evidence-dependent question")
        contract = instrumentation_evidence_contract(graph, question.arguments)
        if not contract["accepted"]:
            raise RuntimeError(f"seed {seed} fails reasoning evidence contract: {contract}")
        family = make_control_signal_position_family(graph, question)

        state_rows = []
        artifacts_by_position = {}
        for state in family.states:
            artifacts = render_graph(
                state.graph,
                svg_width=2800,
                svg_height=2100,
                font_size=18,
                png_width=1800,
                png_height=1350,
            )
            reports = validate_artifacts(
                artifacts,
                state.question,
                png_width=1800,
                png_height=1350,
                font_size=18,
                svg_ref=f"family-{family_index:02d}/{state.position}.svg",
            )
            failed = {
                name: report.failed_codes() for name, report in reports.items() if not report.ok
            }
            if (
                failed
                or not validate_graph(state.graph, spec=state.question).ok
                or not validate_oracle(state.graph, state.question).ok
            ):
                raise RuntimeError(
                    f"family {family_index} {state.position} failed validation: {failed}"
                )
            process_audit = verify_svg_process_graph(
                state.graph, artifacts.svg_text, state.question
            )
            typed_audit, typed_matches = audit_svg_typed_graph(state.graph, artifacts.svg_text)
            if (
                not process_audit.reconstruction.complete
                or not process_audit.graph_relationships_match
            ):
                raise RuntimeError(f"process SVG reconstruction failed: {process_audit.issues}")
            if not typed_audit.complete or not typed_matches:
                raise RuntimeError(f"typed SVG reconstruction failed: {typed_audit.issues}")
            artifacts_by_position[state.position] = artifacts
            strategy_predictions = instrumentation_strategy_predictions(
                state.graph, state.question.arguments
            )
            stem = f"family-{family_index:02d}-{state.position}"
            (output / f"{stem}.png").write_bytes(artifacts.png_bytes)
            (output / f"{stem}.svg").write_text(artifacts.svg_text, encoding="utf-8")
            (output / f"{stem}.graph.json").write_text(
                json.dumps(state.graph.model_dump(mode="json"), indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
            )
            (output / f"{stem}.question.json").write_text(
                json.dumps(state.question.model_dump(mode="json"), indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
            )
            state_rows.append(
                {
                    "position": state.position,
                    "answer": state.answer,
                    "strategy_predictions": strategy_predictions,
                    "question_prompt_unchanged": state.question.prompt == question.prompt,
                    "process_pipe_count": sum(
                        edge.kind.value == "process_pipe" for edge in state.graph.connections
                    ),
                    "measurement_link_count": sum(
                        edge.kind.value == "measurement_link" for edge in state.graph.connections
                    ),
                    "control_signal_count": sum(
                        edge.kind.value == "control_signal" for edge in state.graph.connections
                    ),
                    "validation_gates": {name: report.ok for name, report in reports.items()},
                    "typed_svg_reconstruction_complete": typed_audit.complete,
                    "typed_svg_relationships_match": typed_matches,
                    "independent_png_typed_reconstruction": "not_implemented",
                }
            )

        component_map = graph.component_map()
        allowed_label_tags = {component_map[item].tag for item in family.route_valve_ids}
        base_svg = _remove_signal_polylines(
            artifacts_by_position["first"].svg_text, allowed_label_tags
        )
        for position in ("middle", "last"):
            if (
                _remove_signal_polylines(
                    artifacts_by_position[position].svg_text, allowed_label_tags
                )
                != base_svg
            ):
                raise RuntimeError(
                    "matched family changed SVG outside signal paths and selected-route valve labels"
                )
        image_diffs = []
        for first_pos, second_pos in (("first", "middle"), ("middle", "last")):
            confined, changed_pixels = _pixel_diff_confined(
                artifacts_by_position[first_pos].png_bytes,
                artifacts_by_position[second_pos].png_bytes,
                (
                    artifacts_by_position[first_pos].svg_text,
                    artifacts_by_position[second_pos].svg_text,
                ),
                allowed_label_tags,
            )
            if not confined:
                raise RuntimeError(f"pixel changes escaped signal paths: {first_pos}->{second_pos}")
            image_diffs.append(
                {
                    "from": first_pos,
                    "to": second_pos,
                    "changed_pixels": changed_pixels,
                    "confined_to_signal_paths_and_declared_route_labels": True,
                }
            )

        branch_count = sum(component.type is ComponentType.VESSEL for component in graph.components)
        valves_per_branch = (
            sum(component.type is ComponentType.CONTROL_VALVE for component in graph.components)
            // branch_count
        )
        topology_classes.add(f"two_routes_{valves_per_branch}_valves_per_route")
        rows.append(
            {
                "seed": seed,
                "topology_class": f"two_routes_{valves_per_branch}_valves_per_route",
                "component_count": len(graph.components),
                "family_question": question.prompt,
                "signal_connection_id": family.changed_signal_id,
                "route_valve_order": [component_map[item].tag for item in family.route_valve_ids],
                "answers_by_position": {state.position: state.answer for state in family.states},
                "base_question_strategy_contract": contract["predictions"],
                "shortcut_accuracy_over_three_variants": {
                    strategy: sum(
                        row["strategy_predictions"].get(strategy) == row["answer"]
                        for row in state_rows
                    )
                    for strategy in (
                        "first_valve_on_route",
                        "middle_valve_on_route",
                        "last_valve_on_route",
                        "nearest_control_valve",
                    )
                },
                "process_only_returns_ambiguous_set": all(
                    isinstance(row["strategy_predictions"]["process_only"], tuple)
                    for row in state_rows
                ),
                "states": state_rows,
                "svg_identical_outside_signal_paths_and_route_valve_labels": True,
                "permitted_label_adjustments": sorted(allowed_label_tags),
                "pixel_diff_checks": image_diffs,
            }
        )

    manifest = {
        "schema_version": "instrument-signal-families-v1",
        "generator_source_commit": subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, check=True, capture_output=True, text=True
        ).stdout.strip(),
        "status": "matched semantic intervention families; model and human review pending",
        "family_count": len(rows),
        "variant_count": sum(len(row["states"]) for row in rows),
        "topology_classes": sorted(topology_classes),
        "topology_class_count": len(topology_classes),
        "shortcut_baseline_accuracy": {
            strategy: {
                "correct": sum(
                    family["shortcut_accuracy_over_three_variants"][strategy] for family in rows
                ),
                "total": len(rows) * 3,
            }
            for strategy in (
                "first_valve_on_route",
                "middle_valve_on_route",
                "last_valve_on_route",
                "nearest_control_valve",
            )
        },
        "process_only_ambiguity_count": {
            "ambiguous": 3 * sum(family["process_only_returns_ambiguous_set"] for family in rows),
            "total": 3 * len(rows),
        },
        "intervention": "The controller signal target moves among first, middle and last valves. Tags, process pipes, measurement links, layout hints and question prompts remain identical. The renderer may adjust labels of valves on the selected route to keep signal lines legible; those local label boxes are explicitly included in pixel-difference bounds.",
        "families": rows,
    }
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    (output / "README.md").write_text(
        "# Instrument signal assignment families v1\n\n"
        "Each family has the same process drawing, equipment tags, measurement links, and exact question text across three states. Only one controller-signal endpoint changes: first, middle, or last valve on the selected route. The oracle answer is recomputed for every state. SVG differences outside signal paths and labels of selected-route valves are rejected; PNG changes are confined to the old/new signal paths plus those explicitly listed valve-label bounds.\n\n"
        "Every state passed the graph, oracle, geometry, SVG typed-relationship, and raster corroboration gates. The raster corroboration remains SVG-guided; independent PNG typed-edge reconstruction and model evaluation are not claimed.\n"
    )
    return manifest


if __name__ == "__main__":
    result = build()
    print(
        json.dumps(
            {key: result[key] for key in ("family_count", "variant_count", "topology_classes")},
            indent=2,
        )
    )
