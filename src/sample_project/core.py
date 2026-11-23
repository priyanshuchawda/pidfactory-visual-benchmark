"""Pure, typed example functions that are easy to test."""


def normalize_label(value: str) -> str:
    """Strip, normalize case and collapse whitespace in a nonempty label.

    Args:
        value: User-supplied text to normalize.

    Returns:
        A casefolded, single-space-separated label.

    Raises:
        ValueError: If no non-whitespace characters are present.
    """
    normalized = " ".join(value.split()).casefold()
    if not normalized:
        raise ValueError("label must contain non-whitespace characters")
    return normalized
