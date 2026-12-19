"""Plimsoll: Statistical slice-level regression gating for ML model promotion."""

from plimsoll.core.errors import (
    ComputationError,
    DataValidationError,
    PlimsollError,
    PolicyError,
)
from plimsoll.core.report import run_check
from plimsoll.core.schema import Policy, Report, load_policy, load_policy_from_yaml

__version__ = "0.1.0"

__all__ = [
    "ComputationError",
    "DataValidationError",
    "PlimsollError",
    "Policy",
    "PolicyError",
    "Report",
    "__version__",
    "load_policy",
    "load_policy_from_yaml",
    "run_check",
]
