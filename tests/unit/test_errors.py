"""Unit tests for the typed exception hierarchy and package metadata."""

from __future__ import annotations

import pytest

import releasegate
from releasegate.core.errors import (
    ComputationError,
    DataValidationError,
    PolicyError,
    ReleaseGateError,
)


def test_version_is_semver_string() -> None:
    """Package exposes a semantic version string."""
    assert releasegate.__version__ == "0.1.0"


@pytest.mark.parametrize(
    "exc_cls",
    [DataValidationError, PolicyError, ComputationError],
)
def test_error_subclasses_inherit_releasegate_error(
    exc_cls: type[ReleaseGateError],
) -> None:
    """All domain exceptions inherit from ReleaseGateError."""
    err = exc_cls("something failed")
    assert isinstance(err, ReleaseGateError)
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
