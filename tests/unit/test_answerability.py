"""Finite completion answerability proofs over intervention families."""

from __future__ import annotations

from io import BytesIO

from PIL import Image, ImageDraw

from pidfactory.answerability import (
    AnswerabilityStatus,
    assess_family_answerability,
    edge_pixel_mask,
    mask_png_region,
    visible_pixels_equal,
)
from pidfactory.domain.interventions import (
    AllOf,
    AnyOf,
    VariableGate,
    make_dependency_intervention_family,
)
from pidfactory.layout.framing import ViewBox
from pidfactory.layout.geometry import GeometryIR, Point, Rect


def _family():
    return make_dependency_intervention_family(
        AllOf((VariableGate("A"), AnyOf((VariableGate("B"), VariableGate("C"))))),
        seed=23,
    )


def test_hidden_branch_is_underdetermined_only_in_the_relevant_context() -> None:
    family = _family()
    assessment = assess_family_answerability(
        family,
        observed={"A": True, "C": False},
        hidden_variables=("B",),
    )

    assert assessment.status is AnswerabilityStatus.UNDERDETERMINED
    assert assessment.answer is None
    assert assessment.witness_answers is not None
    assert {item.answer for item in assessment.witness_answers} == {False, True}
    assert len(assessment.completions) == 2


def test_hidden_variable_can_be_irrelevant_in_other_contexts() -> None:
    family = _family()
    disabled_shared = assess_family_answerability(
        family,
        observed={"A": False, "C": False},
        hidden_variables=("B",),
    )
    enabled_other_alternative = assess_family_answerability(
        family,
        observed={"A": True, "C": True},
        hidden_variables=("B",),
    )

    assert disabled_shared.status is AnswerabilityStatus.DETERMINATE
    assert disabled_shared.answer is False
    assert enabled_other_alternative.status is AnswerabilityStatus.DETERMINATE
    assert enabled_other_alternative.answer is True


def test_empty_allowed_completion_set_is_certified_infeasible() -> None:
    assessment = assess_family_answerability(
        _family(),
        observed={"A": True, "C": False},
        hidden_variables=("B",),
        allowed_states=(),
    )
    assert assessment.status is AnswerabilityStatus.INFEASIBLE
    assert assessment.answer is None
    assert assessment.completions == ()


def test_answerability_rejects_incomplete_or_overlapping_evidence_partition() -> None:
    family = _family()
    try:
        assess_family_answerability(
            family, observed={"A": True}, hidden_variables=("B",)
        )
    except ValueError as exc:
        assert "partition" in str(exc)
    else:
        raise AssertionError("incomplete variable partition was accepted")

    try:
        assess_family_answerability(
            family,
            observed={"A": True, "B": False},
            hidden_variables=("B", "C"),
        )
    except ValueError as exc:
        assert "both observed and hidden" in str(exc)
    else:
        raise AssertionError("overlapping evidence partition was accepted")


def test_edge_mask_hides_route_pixels_and_checks_visible_equivalence() -> None:
    geometry = GeometryIR(
        canvas=Rect(0, 0, 100, 100),
        component_boxes={},
        junction_points={},
        port_points={},
        routes={"L001": (Point(20, 50), Point(80, 50))},
        segments=(),
        labels=(),
        crossings=(),
    )
    view_box = ViewBox(0, 0, 100, 100)
    mask = edge_pixel_mask(
        geometry, "L001", view_box, image_width=100, image_height=100, padding_px=2
    )
    assert mask.to_dict() == {"left": 18, "top": 48, "right": 83, "bottom": 53}

    images: list[bytes] = []
    for arrow_x in (40, 65):
        image = Image.new("RGB", (100, 100), "white")
        ImageDraw.Draw(image).rectangle((arrow_x, 48, arrow_x + 2, 52), fill="black")
        output = BytesIO()
        image.save(output, format="PNG")
        images.append(output.getvalue())
    masked = [mask_png_region(item, mask) for item in images]
    assert visible_pixels_equal(masked[0], masked[1], mask, mask)

    outside = Image.open(BytesIO(masked[1])).convert("RGB")
    ImageDraw.Draw(outside).point((5, 5), fill="black")
    output = BytesIO()
    outside.save(output, format="PNG")
    assert not visible_pixels_equal(masked[0], output.getvalue(), mask, mask)
