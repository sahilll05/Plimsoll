"""Typed exception hierarchy for ReleaseGate.

All domain errors subclass :class:`ReleaseGateError` so callers (CLI, Action,
browser worker) can deterministically map failures to exit codes and user-facing
messages.
"""

from __future__ import annotations


class ReleaseGateError(Exception):
    """Base exception for all ReleaseGate errors.

    Args:
        message: Clear description of what failed and where.
        hint: Optional actionable suggestion on how to fix the issue.
    """

    def __init__(self, message: str, *, hint: str | None = None) -> None:
        self.message = message
        self.hint = hint
        full_message = f"{message} Hint: {hint}" if hint else message
        super().__init__(full_message)


class DataValidationError(ReleaseGateError):
    """Raised when prediction log input violates schema or validation checks."""


class PolicyError(ReleaseGateError):
    """Raised when a policy YAML file or predicate expression is invalid."""


class ComputationError(ReleaseGateError):
    """Raised when an internal numerical or statistical computation cannot proceed."""
