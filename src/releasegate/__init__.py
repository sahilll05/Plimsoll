"""ReleaseGate: Statistical slice-level regression gating for ML model promotion."""

from releasegate.core.errors import (
    ComputationError,
    DataValidationError,
    PolicyError,
    ReleaseGateError,
)
from releasegate.core.report import run_check
from releasegate.core.schema import Policy, Report, load_policy, load_policy_from_yaml

__version__ = "0.1.0"

__all__ = [
    "ComputationError",
    "DataValidationError",
    "Policy",
    "PolicyError",
    "ReleaseGateError",
    "Report",
    "__version__",
    "load_policy",
    "load_policy_from_yaml",
    "run_check",
]
