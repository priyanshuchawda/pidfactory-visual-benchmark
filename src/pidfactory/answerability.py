"""Exact answerability over an explicitly bounded intervention completion set."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from io import BytesIO
from itertools import product
from math import ceil, floor
from typing import Any

from PIL import Image, ImageDraw

from pidfactory.domain.interventions import ReachabilityInterventionFamily
from pidfactory.layout.framing import ViewBox
from pidfactory.layout.geometry import GeometryIR


class AnswerabilityStatus(StrEnum):
    """Whether the declared visible evidence fixes a unique answer."""

    DETERMINATE = "determinate"
    UNDERDETERMINED = "underdetermined"
    INFEASIBLE = "infeasible"


@dataclass(frozen=True)
class FeasibleCompletion:
    """One complete hidden-state assignment and its graph-oracle answer."""

    state: tuple[bool, ...]
    assignment: dict[str, bool]
    answer: bool


@dataclass(frozen=True)
class AnswerabilityAssessment:
    """Finite proof result over all declared completions."""

    status: AnswerabilityStatus
    observed: dict[str, bool]
    hidden_variables: tuple[str, ...]
    completions: tuple[FeasibleCompletion, ...]
    answer: bool | None
    witness_answers: tuple[FeasibleCompletion, FeasibleCompletion] | None
    proof_method: str = "exhaustive_intervention_state_enumeration"

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status.value,
            "observed": self.observed,
            "hidden_variables": list(self.hidden_variables),
            "completion_count": len(self.completions),
            "completions": [
                {
                    "assignment": item.assignment,
                    "answer": item.answer,
                }
                for item in self.completions
            ],
            "answer": self.answer,
            "witness_answers": (
                [
                    {"assignment": item.assignment, "answer": item.answer}
                    for item in self.witness_answers
                ]
                if self.witness_answers
                else None
            ),
            "proof_method": self.proof_method,
        }


@dataclass(frozen=True)
class PixelMask:
    """Half-open pixel rectangle used to hide a declared edge's raster evidence."""

    left: int
    top: int
    right: int
    bottom: int

    def to_dict(self) -> dict[str, int]:
        return {
            "left": self.left,
            "top": self.top,
            "right": self.right,
            "bottom": self.bottom,
        }


def edge_pixel_mask(
    geometry: GeometryIR,
    edge_id: str,
    view_box: ViewBox,
    *,
    image_width: int,
    image_height: int,
    padding_px: int = 12,
) -> PixelMask:
    """Find a conservative raster mask covering one edge and its arrowheads."""
    if image_width <= 0 or image_height <= 0 or padding_px < 0:
        raise ValueError("image dimensions must be positive and mask padding non-negative")
    route = geometry.routes.get(edge_id)
    if route is None or len(route) < 2:
        raise ValueError(f"geometry has no route for intervention edge {edge_id}")
    if view_box.width <= 0 or view_box.height <= 0:
        raise ValueError("viewBox dimensions must be positive")
    pixel_points = tuple(
        (
            (point.x - view_box.x) * image_width / view_box.width,
            (point.y - view_box.y) * image_height / view_box.height,
        )
        for point in route
    )
    left = max(0, floor(min(x for x, _ in pixel_points)) - padding_px)
    top = max(0, floor(min(y for _, y in pixel_points)) - padding_px)
    right = min(image_width, ceil(max(x for x, _ in pixel_points)) + padding_px + 1)
    bottom = min(image_height, ceil(max(y for _, y in pixel_points)) + padding_px + 1)
    if left >= right or top >= bottom:
        raise ValueError(f"edge {edge_id} has an empty pixel mask")
    return PixelMask(left, top, right, bottom)


def mask_png_region(
    png_bytes: bytes,
    mask: PixelMask,
    *,
    fill: tuple[int, int, int] = (190, 196, 205),
) -> bytes:
    """Apply a visible, opaque neutral mask to a PNG region."""
    with Image.open(BytesIO(png_bytes)) as source:
        image = source.convert("RGB")
    if not (0 <= mask.left < mask.right <= image.width):
        raise ValueError("pixel mask horizontal bounds are outside the image")
    if not (0 <= mask.top < mask.bottom <= image.height):
        raise ValueError("pixel mask vertical bounds are outside the image")
    ImageDraw.Draw(image).rectangle(
        (mask.left, mask.top, mask.right - 1, mask.bottom - 1),
        fill=fill,
    )
    output = BytesIO()
    image.save(output, format="PNG", optimize=False)
    return output.getvalue()


def visible_pixels_equal(
    first_png: bytes, second_png: bytes, first_mask: PixelMask, second_mask: PixelMask
) -> bool:
    """Check exact equality of all visible pixels outside identical mask bounds."""
    if first_mask != second_mask:
        return False
    with Image.open(BytesIO(first_png)) as first_source, Image.open(BytesIO(second_png)) as second_source:
        first = first_source.convert("RGB")
        second = second_source.convert("RGB")
    if first.size != second.size:
        return False
    mask = first_mask
    if not (0 <= mask.left < mask.right <= first.width):
        return False
    if not (0 <= mask.top < mask.bottom <= first.height):
        return False
    regions = (
        (0, 0, mask.left, first.height),
        (mask.right, 0, first.width, first.height),
        (mask.left, 0, mask.right, mask.top),
        (mask.left, mask.bottom, mask.right, first.height),
    )
    return all(first.crop(region).tobytes() == second.crop(region).tobytes() for region in regions)


def assess_family_answerability(
    family: ReachabilityInterventionFamily,
    *,
    observed: dict[str, bool],
    hidden_variables: tuple[str, ...],
    allowed_states: tuple[tuple[bool, ...], ...] | None = None,
) -> AnswerabilityAssessment:
    """Exhaustively assess a question over a declared finite family of worlds.

    ``observed`` and ``hidden_variables`` must partition the family variables.
    The result is exact only within that intervention completion space.
    """
    names = family.variable_names or tuple(chr(65 + i) for i in range(len(family.variable_edge_ids)))
    if len(names) > 6:
        raise ValueError("answerability enumeration is bounded to six binary variables")
    if set(observed) & set(hidden_variables):
        raise ValueError("a variable cannot be both observed and hidden")
    if set(observed) | set(hidden_variables) != set(names):
        raise ValueError("observed and hidden variables must partition the family variables")
    if any(not isinstance(value, bool) for value in observed.values()):
        raise ValueError("observed intervention values must be Boolean")
    if len(set(hidden_variables)) != len(hidden_variables):
        raise ValueError("hidden variable names must be unique")

    by_state = {variant.state: variant.expected_answer for variant in family.variants}
    all_states = set(product((False, True), repeat=len(names)))
    if set(by_state) != all_states:
        raise ValueError("answerability requires a complete, unique family state space")
    feasible_states = set(allowed_states) if allowed_states is not None else all_states
    if not feasible_states.issubset(all_states):
        raise ValueError("allowed completion states must belong to the validated family")

    completions: list[FeasibleCompletion] = []
    for state in sorted(feasible_states):
        assignment = dict(zip(names, state, strict=True))
        if all(assignment[name] is value for name, value in observed.items()):
            completions.append(
                FeasibleCompletion(state, assignment, by_state[state])
            )

    if not completions:
        return AnswerabilityAssessment(
            AnswerabilityStatus.INFEASIBLE,
            dict(observed),
            hidden_variables,
            (),
            None,
            None,
        )
    answers = {item.answer for item in completions}
    if len(answers) == 1:
        answer = next(iter(answers))
        return AnswerabilityAssessment(
            AnswerabilityStatus.DETERMINATE,
            dict(observed),
            hidden_variables,
            tuple(completions),
            answer,
            None,
        )
    first = completions[0]
    second = next(item for item in completions if item.answer is not first.answer)
    return AnswerabilityAssessment(
        AnswerabilityStatus.UNDERDETERMINED,
        dict(observed),
        hidden_variables,
        tuple(completions),
        None,
        (first, second),
    )
