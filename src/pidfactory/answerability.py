"""Exact answerability over an explicitly bounded intervention completion set."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from itertools import product
from typing import Any

from pidfactory.domain.interventions import ReachabilityInterventionFamily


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


def assess_family_answerability(
    family: ReachabilityInterventionFamily,
    *,
    observed: dict[str, bool],
    hidden_variables: tuple[str, ...],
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

    completions: list[FeasibleCompletion] = []
    for state in sorted(all_states):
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
