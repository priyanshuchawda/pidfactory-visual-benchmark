"""Finite completion answerability proofs over intervention families."""

from __future__ import annotations

from pidfactory.answerability import AnswerabilityStatus, assess_family_answerability
from pidfactory.domain.interventions import (
    AllOf,
    AnyOf,
    VariableGate,
    make_dependency_intervention_family,
)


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
