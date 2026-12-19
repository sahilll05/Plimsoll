"""Unit tests for the typed exception hierarchy and package metadata."""

from __future__ import annotations

import pytest

import plimsoll
from plimsoll.core.errors import (
    ComputationError,
    DataValidationError,
    PlimsollError,
    PolicyError,
)


def test_version_is_semver_string() -> None:
    """Package exposes a semantic version string."""
    assert plimsoll.__version__ == "0.1.0"


@pytest.mark.parametrize(
    "exc_cls",
    [DataValidationError, PolicyError, ComputationError],
)
def test_error_subclasses_inherit_plimsoll_error(
    exc_cls: type[PlimsollError],
) -> None:
    """All domain exceptions inherit from PlimsollError."""
    err = exc_cls("something failed")
    assert isinstance(err, PlimsollError)
    assert err.message == "something failed"
    assert err.hint is None
    assert str(err) == "something failed"


def test_error_formats_actionable_hint() -> None:
    """Providing a hint appends actionable guidance to the exception string."""
    err = DataValidationError(
        "Missing required column 'baseline_pred'.",
        hint="Map it under data.columns.baseline_pred in policy.yaml.",
    )
    assert err.hint == "Map it under data.columns.baseline_pred in policy.yaml."
    assert (
        str(err) == "Missing required column 'baseline_pred'. "
        "Hint: Map it under data.columns.baseline_pred in policy.yaml."
    )
