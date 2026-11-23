"""Behavioral tests for the sample package."""

import pytest

from sample_project import normalize_label


@pytest.mark.parametrize(
    ("original", "expected"),
    [
        ("Hello World", "hello world"),
        ("  Multiple   Spaces\tHere ", "multiple spaces here"),
        ("Straße", "strasse"),
        ("Already-clean", "already-clean"),
    ],
)
def test_normalize_label_valid(original: str, expected: str) -> None:
    assert normalize_label(original) == expected


@pytest.mark.parametrize("original", ["", "   ", "\t\n"])
def test_normalize_label_rejects_empty(original: str) -> None:
    with pytest.raises(ValueError, match="non-whitespace"):
        normalize_label(original)
