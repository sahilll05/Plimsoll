"""Integration tests for the ReleaseGate CLI commands and §7.4 exit codes."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from examples.generate_synthetic import SyntheticConfig, write_synthetic_bundle


def _run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "releasegate.cli.main", *args],
        capture_output=True,
        text=True,
        check=False,
    )


def test_cli_version_and_validate_policy(tmp_path: Path) -> None:
    """--version exits 0 and validate-policy prints effective policy JSON."""
    res_ver = _run_cli("--version")
    assert res_ver.returncode == 0
    assert "0.1.0" in res_ver.stdout

    res_val = _run_cli("validate-policy", "examples/fraud_demo/policy.yaml")
    assert res_val.returncode == 0
    parsed = json.loads(res_val.stdout)
    assert parsed["version"] == 1
    assert parsed["metric"] == "accuracy"

    bad_pol = tmp_path / "bad.yaml"
    bad_pol.write_text("unknown_key: 1\n", encoding="utf-8")
    res_bad = _run_cli("validate-policy", str(bad_pol))
    assert res_bad.returncode == 3


def test_cli_check_exit_codes_pass_fail_warn_and_errors(tmp_path: Path) -> None:
    """CLI check returns 0 (PASS), 1 (FAIL), 2 (WARN), 1 (--fail-on-warn), 3 (error)."""
    # FAIL on fraud_demo
    fail_out = tmp_path / "fail_out"
    res_fail = _run_cli(
        "check",
        "--data",
        "examples/fraud_demo/preds.csv",
        "--policy",
        "examples/fraud_demo/policy.yaml",
        "--out-dir",
        str(fail_out),
        "--format",
        "json,md,html",
        "--quiet",
    )
    assert res_fail.returncode == 1
    assert (fail_out / "report.json").exists()
    assert (fail_out / "report.md").exists()
    assert (fail_out / "report.html").exists()

    # PASS case
    pass_dir = tmp_path / "pass_data"
    data_path, _ = write_synthetic_bundle(
        pass_dir, SyntheticConfig(rows=1000, seed=10, inject_default_regression=False)
    )
    pass_out = tmp_path / "pass_out"
    res_pass = _run_cli(
        "check",
        "--data",
        str(data_path),
        "--policy",
        "examples/policies/lenient.yaml",
        "--out-dir",
        str(pass_out),
        "--format",
        "md",
        "--seed",
        "99",
    )
    assert res_pass.returncode == 0
    # §12: Always writes JSON even when --format md is passed
    assert (pass_out / "report.json").exists()
    assert (pass_out / "report.md").exists()
    assert not (pass_out / "report.html").exists()

    # WARN case (no-label mode exceeding max_rate -> ceiling WARN) and --fail-on-warn
    warn_policy = tmp_path / "warn_nolabel.yaml"
    warn_policy.write_text(
        """version: 1
data:
  columns:
    id: txn_id
    label: null
    baseline_pred: baseline_pred
    candidate_pred: candidate_pred
  exclude_features: [txn_id]
slicing:
  min_slice_support: 200
rules:
  - id: max-disagreement
    type: disagreement_rate
    max_rate: 0.01
""",
        encoding="utf-8",
    )
    warn_out = tmp_path / "warn_out"
    res_warn = _run_cli(
        "check",
        "--data",
        "examples/fraud_demo/preds.csv",
        "--policy",
        str(warn_policy),
        "--out-dir",
        str(warn_out),
        "--quiet",
    )
    assert res_warn.returncode == 2

    res_warn_fail = _run_cli(
        "check",
        "--data",
        "examples/fraud_demo/preds.csv",
        "--policy",
        str(warn_policy),
        "--out-dir",
        str(warn_out),
        "--fail-on-warn",
        "--quiet",
    )
    assert res_warn_fail.returncode == 1

    # Invalid usage / format -> exit 3
    res_bad_fmt = _run_cli(
        "check",
        "--data",
        str(data_path),
        "--policy",
        "examples/policies/lenient.yaml",
        "--format",
        "xml",
    )
    assert res_bad_fmt.returncode == 3

    # Missing file -> exit 3
    res_missing = _run_cli(
        "check",
        "--data",
        str(tmp_path / "missing.csv"),
        "--policy",
        "examples/policies/lenient.yaml",
    )
    assert res_missing.returncode == 3


def test_cli_inspect_and_demo(tmp_path: Path) -> None:
    """inspect prints data quality summary with exit 0; demo runs FAIL example."""
    res_inspect = _run_cli(
        "inspect",
        "--data",
        "examples/fraud_demo/preds.csv",
        "--policy",
        "examples/fraud_demo/policy.yaml",
    )
    assert res_inspect.returncode == 0
    assert "8,000" in res_inspect.stdout

    demo_dir = tmp_path / "demo_run"
    res_demo = _run_cli("demo", "--out-dir", str(demo_dir), "--quiet")
    assert res_demo.returncode == 1
    assert (demo_dir / "report.json").exists()
    assert (demo_dir / "report.md").exists()
    assert (demo_dir / "report.html").exists()
