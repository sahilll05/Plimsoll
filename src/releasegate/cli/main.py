"""Typer CLI for ReleaseGate."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Annotated

import numpy as np
import pandas as pd
import typer
from rich.console import Console
from rich.table import Table

from releasegate import __version__, load_policy, run_check
from releasegate.core.errors import ComputationError, DataValidationError, PolicyError
from releasegate.core.loader import load_dataset
from releasegate.core.schema import Report, Verdict

EXIT_PASS = 0
EXIT_FAIL = 1
EXIT_WARN = 2
EXIT_USAGE_OR_INPUT = 3
EXIT_INTERNAL = 4

_VALID_FORMATS = frozenset({"json", "md", "html"})

app = typer.Typer(
    name="releasegate",
    help="Statistical slice-level regression gating for ML model promotion.",
    no_args_is_help=True,
    add_completion=False,
)


def _console(*, quiet: bool = False) -> Console:
    return Console(quiet=quiet, stderr=False)


def _parse_formats(fmt: str) -> set[str]:
    parts = {item.strip().lower() for item in fmt.split(",") if item.strip()}
    unknown = parts - _VALID_FORMATS
    if unknown or not parts:
        raise PolicyError(
            f"Invalid --format value '{fmt}'.",
            hint="Use a comma-separated subset of: json, md, html.",
        )
    # §12: Always write JSON to --out-dir.
    parts.add("json")
    return parts


def _verdict_exit_code(verdict: Verdict, *, fail_on_warn: bool) -> int:
    if verdict == "PASS":
        return EXIT_PASS
    if verdict == "WARN":
        return EXIT_FAIL if fail_on_warn else EXIT_WARN
    return EXIT_FAIL


def _write_reports(report: Report, out_dir: Path, formats: set[str]) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    json_path = out_dir / "report.json"
    json_path.write_text(report.to_json() + "\n", encoding="utf-8")
    written.append(json_path)
    if "md" in formats:
        md_path = out_dir / "report.md"
        md_path.write_text(report.to_markdown(), encoding="utf-8")
        written.append(md_path)
    if "html" in formats:
        html_path = out_dir / "report.html"
        html_path.write_text(report.to_html(), encoding="utf-8")
        written.append(html_path)
    return written


def _print_report_summary(console: Console, report: Report, written: list[Path]) -> None:
    style_map = {"PASS": "bold green", "WARN": "bold yellow", "FAIL": "bold red"}
    console.print(f"\n[{style_map[report.verdict]}]Verdict: {report.verdict}[/]")
    console.print(report.summary)

    table = Table(title="Policy Rules", show_header=True)
    table.add_column("Rule")
    table.add_column("Type")
    table.add_column("Status")
    table.add_column("Message")
    for rule in report.rules:
        table.add_row(rule.id, rule.type, rule.status.upper(), rule.message)
    console.print(table)

    console.print(f"Reports written to: {', '.join(str(p) for p in written)}")


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"releasegate {__version__}")
        raise typer.Exit(code=EXIT_PASS)


@app.callback()
def main_callback(
    version: Annotated[
        bool,
        typer.Option(
            "--version",
            callback=_version_callback,
            is_eager=True,
            help="Show ReleaseGate version and exit.",
        ),
    ] = False,
) -> None:
    """ReleaseGate CLI root callback."""


@app.command()
def check(
    data: Annotated[Path, typer.Option("--data", help="Path to CSV or Parquet prediction log.")],
    policy: Annotated[Path, typer.Option("--policy", help="Path to YAML policy file.")],
    out_dir: Annotated[
        Path, typer.Option("--out-dir", help="Directory for report outputs.")
    ] = Path("releasegate-report"),
    fmt: Annotated[
        str, typer.Option("--format", help="Comma-separated formats: json,md,html.")
    ] = "json,md,html",
    fail_on_warn: Annotated[
        bool, typer.Option("--fail-on-warn", help="Return exit code 1 on WARN.")
    ] = False,
    seed: Annotated[int | None, typer.Option("--seed", help="Override policy random_seed.")] = None,
    quiet: Annotated[bool, typer.Option("--quiet", help="Suppress Rich console output.")] = False,
) -> None:
    """Evaluate a candidate model against a baseline and emit reports."""
    formats = _parse_formats(fmt)
    report = run_check(data=data, policy=policy, seed=seed)
    written = _write_reports(report, out_dir, formats)
    _print_report_summary(_console(quiet=quiet), report, written)
    raise typer.Exit(code=_verdict_exit_code(report.verdict, fail_on_warn=fail_on_warn))


@app.command("validate-policy")
def validate_policy_cmd(
    policy: Annotated[Path, typer.Argument(help="Path to YAML policy file.")],
) -> None:
    """Strictly validate a YAML policy and print the effective policy JSON."""
    loaded = load_policy(policy)
    typer.echo(json.dumps(loaded.model_dump(mode="json"), indent=2))


@app.command()
def inspect(
    data: Annotated[Path, typer.Option("--data", help="Path to CSV or Parquet prediction log.")],
    policy: Annotated[Path, typer.Option("--policy", help="Path to YAML policy file.")],
) -> None:
    """Run loader validation and print a data-quality summary without a verdict."""
    loaded_policy = load_policy(policy)
    dataset = load_dataset(data, loaded_policy)
    console = _console(quiet=False)
    table = Table(title="Dataset Inspection", show_header=True)
    table.add_column("Field")
    table.add_column("Value")
    table.add_row("Rows", f"{dataset.meta.rows:,}")
    table.add_row("Rows with label", f"{dataset.meta.rows_with_label:,}")
    table.add_row("Excluded null labels", f"{dataset.meta.excluded_null_labels:,}")
    table.add_row("Has scores", str(dataset.has_scores))
    table.add_row("Has latency", str(dataset.has_latency))
    table.add_row("Active slice features", ", ".join(dataset.feature_columns))
    table.add_row(
        "Ignored constant features",
        ", ".join(dataset.meta.ignored_constant_columns) or "none",
    )
    table.add_row("Data hash", dataset.meta.data_hash)
    console.print(table)
    if dataset.meta.warnings:
        console.print("[yellow]Warnings:[/]")
        for warn in dataset.meta.warnings:
            console.print(f"- {warn}")


def _write_standalone_demo_bundle(
    out_dir: Path, *, rows: int = 8000, seed: int = 1234
) -> tuple[Path, Path]:
    rng = np.random.default_rng(seed)
    regions = rng.choice(["NA", "EU", "APAC", "LATAM"], size=rows, p=[0.35, 0.30, 0.25, 0.10])
    segments = rng.choice(["consumer", "smb", "enterprise"], size=rows, p=[0.60, 0.25, 0.15])
    amounts = np.round(np.exp(rng.normal(loc=5.4, scale=0.95, size=rows)), 2)
    y_true = rng.binomial(1, 0.25, size=rows)
    base_ok = rng.random(rows) < 0.91
    cand_ok = base_ok.copy()
    improve = (~base_ok) & (rng.random(rows) < 0.20)
    cand_ok[improve] = True
    bad_slice = (regions == "APAC") & (amounts > 500.0)
    drop = bad_slice & base_ok & (rng.random(rows) < 0.15)
    cand_ok[drop] = False

    df = pd.DataFrame(
        {
            "txn_id": [f"tx_{i:06d}" for i in range(rows)],
            "region": regions,
            "segment": segments,
            "amount": amounts,
            "label": y_true,
            "baseline_pred": np.where(base_ok, y_true, 1 - y_true),
            "candidate_pred": np.where(cand_ok, y_true, 1 - y_true),
        }
    )
    out_dir.mkdir(parents=True, exist_ok=True)
    data_path = out_dir / "demo_preds.csv"
    policy_path = out_dir / "demo_policy.yaml"
    df.to_csv(data_path, index=False)
    policy_path.write_text(
        """version: 1
data:
  task: binary_classification
  positive_label: 1
  columns:
    id: txn_id
    label: label
    baseline_pred: baseline_pred
    candidate_pred: candidate_pred
  slice_features: auto
  exclude_features: [txn_id]
metric: accuracy
slicing:
  max_depth: 2
  min_slice_support: 150
  numeric_bins: 4
statistics:
  alpha: 0.05
  bootstrap_resamples: 1000
  random_seed: 1234
rules:
  - id: overall-no-regression
    type: overall_delta
    min_delta: -0.005
  - id: slice-regression
    type: slice_delta
    max_regression: 0.02
on_insufficient_data: warn
""",
        encoding="utf-8",
    )
    return data_path, policy_path


@app.command()
def demo(
    out_dir: Annotated[
        Path, typer.Option("--out-dir", help="Directory for demo data and reports.")
    ] = Path("demo"),
    quiet: Annotated[bool, typer.Option("--quiet", help="Suppress Rich console output.")] = False,
) -> None:
    """Generate synthetic data with an injected regression and run a FAIL demo."""
    data_path, policy_path = _write_standalone_demo_bundle(out_dir)
    report = run_check(data=data_path, policy=policy_path)
    written = _write_reports(report, out_dir, {"json", "md", "html"})
    _print_report_summary(_console(quiet=quiet), report, written)
    raise typer.Exit(code=_verdict_exit_code(report.verdict, fail_on_warn=False))


def cli_entrypoint() -> None:
    """Console-script entrypoint mapping exceptions to §7.4 deterministic exit codes."""
    try:
        result = app(standalone_mode=False)
        if isinstance(result, int):
            raise SystemExit(result)
    except SystemExit:
        raise
    except typer.Exit as exc:
        raise SystemExit(exc.exit_code) from exc
    except (typer.Abort, typer.TyperException) as exc:
        Console(stderr=True).print(f"[red]Usage error:[/] {exc}")
        raise SystemExit(EXIT_USAGE_OR_INPUT) from exc
    except (DataValidationError, PolicyError) as exc:
        Console(stderr=True).print(f"[red]Error:[/] {exc}")
        raise SystemExit(EXIT_USAGE_OR_INPUT) from exc
    except ComputationError as exc:
        Console(stderr=True).print(f"[red]Internal computation error:[/] {exc}")
        raise SystemExit(EXIT_INTERNAL) from exc
    except Exception as exc:
        if hasattr(exc, "exit_code"):
            Console(stderr=True).print(f"[red]Usage error:[/] {exc}")
            raise SystemExit(EXIT_USAGE_OR_INPUT) from exc
        Console(stderr=True).print(f"[red]Internal error:[/] {exc}")
        raise SystemExit(EXIT_INTERNAL) from exc


if __name__ == "__main__":
    sys.exit(cli_entrypoint())
