"""Typed exception hierarchy for Plimsoll.

All domain errors subclass :class:`PlimsollError` so callers (CLI, Action,
browser worker) can deterministically map failures to exit codes and user-facing
messages.
"""

from __future__ import annotations


class PlimsollError(Exception):
    """Base exception for all Plimsoll errors.

    Args:
        message: Clear description of what failed and where.
        hint: Optional actionable suggestion on how to fix the issue.
    """

    def __init__(self, message: str, *, hint: str | None = None) -> None:
        self.message = message
        self.hint = hint
        full_message = f"{message} Hint: {hint}" if hint else message
        super().__init__(full_message)


class DataValidationError(PlimsollError):
    """Raised when prediction log input violates schema or validation checks."""


class PolicyError(PlimsollError):
    """Raised when a policy YAML file or predicate expression is invalid."""


class ComputationError(PlimsollError):
    """Raised when an internal numerical or statistical computation cannot proceed."""
