# RULES.md — Mandatory rules for the AI agent building ReleaseGate

> You are building the project described in `PROJECT_DETAIL.md`.
> These rules are **binding**. Where a rule says MUST / MUST NOT, there are no exceptions without explicit owner approval in chat.
> Read **both** files fully before writing any code, then reply with a short summary of your understanding and your proposed M0 plan.

---

## 0. Prime directives

1. **`PROJECT_DETAIL.md` is the source of truth.** Do not invent features, rename public APIs, change the report schema, or alter statistics without asking.
2. **Everything you do is committed to Git.** No work exists until it is committed (and pushed when a remote exists). See §3.
3. **Correctness over speed.** Statistics bugs are silent. Prefer small, tested, reviewable steps.
4. **The owner is learning.** Explain what you built and why (§9). Never leave the owner with code they cannot explain.
5. **One milestone at a time.** Do not start M(n+1) until M(n) acceptance criteria are verified and tagged.

---

## 1. Startup checklist (do this first, in order)

1. Read `PROJECT_DETAIL.md` and `RULES.md` completely.
2. Reply with: (a) a 10-line summary of the project, (b) assumptions you are making, (c) any ambiguities or risks, (d) the concrete plan for M0.
3. Wait for the owner's "go" **only if** you listed ambiguities that block progress; otherwise proceed with M0.
4. Check the environment: Python version (3.10–3.12), `git`, `node`/`npm` (needed from M5), `make`. Report anything missing instead of silently working around it.
5. Initialize the repo if not already a Git repository (`git init -b main`), then create the files from M0.

---

## 2. Working method (the loop for every task)

For each task inside a milestone:

1. **Plan:** state the task, files to touch, and how you will test it (2–5 lines).
2. **Write tests first or alongside** (see §5). For statistics and policy code: tests first.
3. **Implement** the smallest change that satisfies the task.
4. **Run quality gates** (§6): format, lint, typecheck, tests. All must pass.
5. **Update docs/PROGRESS.md** if behavior, API, or decisions changed.
6. **Commit** (§3). Push if a remote exists.
7. **Report** in chat: what changed, how to verify, what is next.

Never batch many unrelated changes into one commit. Never leave the working tree dirty at the end of a task.

---

## 3. Git and GitHub rules (critical)

### 3.1 Repository setup
- Default branch: `main`. Initialize with `git init -b main` if needed.
- Create `.gitignore` in M0 (Python, Node, `.venv`, `__pycache__`, `.pytest_cache`, `.mypy_cache`, `.ruff_cache`, `dist/`, `build/`, `node_modules/`, `.DS_Store`, `*.log`, `.env`, `.env.*`, `web/dist/`, `coverage/`, large generated data).
- Create `LICENSE` (Apache-2.0 unless the owner says otherwise), `README.md`, `CHANGELOG.md`, `PROGRESS.md`.
- If no remote exists, tell the owner exactly how to create the GitHub repo and add the remote (`git remote add origin <url>`) and **ask for the URL**. Until then, commit locally and keep going; push as soon as the remote exists.
- If push fails due to authentication, **stop and tell the owner**. Never try to bypass authentication, store tokens in files, or embed credentials in URLs.

### 3.2 Branching
- `main` must always be green (tests, lint, typecheck pass).
- Work on short-lived branches named `<type>/<short-description>`, e.g. `feat/slicing-engine`, `fix/bh-ordering`, `docs/policy-reference`, `chore/ci-setup`, `test/null-experiment`.
- Merge to `main` via Pull Request when a remote exists (squash or merge commit, owner's preference; default: **squash merge** with a conventional-commit title). While there is no remote, merge locally with `git merge --no-ff` after gates pass.
- Delete merged branches.

### 3.3 Commit rules
**Commit after every completed logical unit of work** (a function with its tests, a module, a doc section, a config change). Target size: one idea per commit, typically < 400 changed lines excluding generated files/data.

**Format: Conventional Commits**

```
<type>(<scope>): <imperative summary, ≤ 72 chars>

<body: what and why, wrapped at 80 cols. Mention tests added and any
 REVIEW-REQUIRED markers.>

Refs: PROJECT_DETAIL §<section>
```

Allowed types: `feat`, `fix`, `test`, `docs`, `refactor`, `perf`, `build`, `ci`, `chore`, `style`, `revert`.
Scopes (use these): `core`, `loader`, `metrics`, `slicing`, `stats`, `policy`, `report`, `cli`, `action`, `web`, `mlflow`, `k8s`, `experiments`, `examples`, `docs`, `ci`, `deps`, `repo`.

Examples:
```
feat(stats): add exact one-sided McNemar test

Implements mcnemar_exact_one_sided using scipy.stats.binomtest.
Covers b+c=0 edge case (p=1.0). Tests compare against hand-computed
2x2 tables.

Refs: PROJECT_DETAIL §8.3
```
```
test(experiments): add null false-positive simulation

500 simulated identical-model comparisons; asserts false FAIL rate
within alpha + tolerance. Results committed under experiments/results.
```

**MUST NOT:**
- Commit failing tests, lint errors, or type errors (the only exception is a commit explicitly titled `test: add failing test for <bug>` on a fix branch, followed by the fix commit).
- Commit secrets, tokens, `.env` files, credentials, personal data, or real customer data.
- Commit large binaries or datasets (> 5 MB). Small synthetic examples (< 2 MB) are allowed. Generate bigger data at runtime via scripts.
- Use `git commit --amend`, `git rebase`, `git reset --hard`, or `git push --force` on commits that were already pushed. Fix forward with a new commit.
- Use `--no-verify` to skip hooks.
- Write vague messages like "update", "fix stuff", "wip", "changes".
- Mix unrelated changes (e.g. a feature and a dependency bump) in one commit.

### 3.4 Pushing and tagging
- Push after **every commit** if a remote exists (or at minimum after each task). Never end a work session with unpushed commits.
- At the end of each milestone: update `CHANGELOG.md` (Keep a Changelog format), then tag: `v0.<milestone>.0-m<N>` during development (e.g. `m1-data-metrics`) and semantic versions for releases (`v0.1.0`). Use annotated tags: `git tag -a v0.1.0 -m "..."` and push tags.
- Open a PR for each branch using the template (`.github/pull_request_template.md`): summary, linked PROJECT_DETAIL sections, how tested, checklist.

### 3.5 Repository hygiene
- `PROGRESS.md` is updated in the **same commit** as the work it describes (or the immediately following `docs(repo)` commit).
- Commit lockfiles (`package-lock.json`; for Python use pinned `requirements-dev.txt` or `uv.lock`/equivalent decided in ADR).
- Keep history linear and readable: the log should tell the story of the build.

---

## 4. Scope and decision rules

1. **No scope creep.** If you think of a useful addition, add it to `docs/ideas.md` (one line) and keep going. Do not build it.
2. **No new runtime dependency** without an ADR in `docs/decisions/` stating: what, why, alternatives, Pyodide compatibility, license, size. Dev-only dependencies need a one-line justification in the commit body.
3. **Pyodide compatibility is a hard constraint for `core/`.** Before adding any import in `core/`, verify it exists in the pinned Pyodide version's package list. Isolate incompatible libs behind optional extras and keep them out of `core/` default paths.
4. **Write an ADR** (`docs/decisions/ADR-NNNN-title.md`, short: context, decision, consequences) for every non-trivial choice: license, hashing scheme, bootstrap p-value definition, web stack, CI layout, etc.
5. **Do not silently deviate** from the spec. If the spec is wrong, impractical, or contradictory, **stop and ask** with: the issue, 2–3 options, your recommendation.
6. **Never fabricate** library APIs, package versions, or Pyodide support. Verify against installed packages, `--help`, or official docs. If you cannot verify, say so.
7. **Do not weaken tests** to make them pass. If a test fails, find the bug or ask whether the spec is wrong.

---

## 5. Testing rules

1. Every function in `core/` has tests. Bug fixes require a regression test.
2. **Stats and policy code (`stats.py`, `policy.py`, `slicing.py`): test first.** Include:
   - reference tests (BH vs `statsmodels`, McNemar against hand-worked tables),
   - edge cases (empty slice, `b+c=0`, single class in slice, all-equal predictions, ties in quantile bins, NaNs),
   - property tests with `hypothesis` (swap models flips delta sign; row permutation invariance; adjusted p ≥ raw p; BH monotonicity).
3. **Determinism:** all randomness through `numpy.random.default_rng(seed)`; tests assert identical output for identical seeds. No hidden global RNG use. Per-slice seeds derived as specified in PROJECT_DETAIL §8.3.
4. **Golden files:** full-run reports on `examples/fraud_demo` are compared (excluding `created_at`, `runtime_seconds`). Updating a golden file requires a commit message line `GOLDEN-UPDATE: <reason>`.
5. **Security tests:** predicate parser must reject injection attempts; YAML must be loaded with `safe_load`.
6. **Coverage:** ≥ 90% for `stats.py`, `policy.py`, `slicing.py`; ≥ 80% overall. CI fails below thresholds.
7. Tests must be fast: unit suite < 60 s. Slow simulations go in `experiments/` and the nightly workflow, with a reduced variant in the normal suite.

---

## 6. Quality gates (all must pass before any commit)

```
make format      # ruff format
make lint        # ruff check
make typecheck   # mypy --strict on src/releasegate/core
make test        # pytest with coverage thresholds
```

- Python code: type hints on all public functions, docstrings (Google or NumPy style, pick one in ADR) with a note on assumptions for stats functions.
- Web code (from M5): `npm run lint`, `npm run typecheck`, `npm test`, Playwright smoke in CI.
- `pre-commit` hooks configured in M0 to run format/lint on staged files.
- CI (`ci.yml`) runs the same gates on Python 3.10, 3.11, 3.12. A red `main` is the top priority to fix.

---

## 7. Code standards

1. **Architecture boundary:** `core/` is pure (no network, no CLI/web imports, no writes to disk, no printing). CLI, Action, web worker, and integrations call `core`; `core` never calls them.
2. **No `eval` / `exec` / `pickle` on user input.** Predicate expressions use the explicit parser. YAML via `safe_load`.
3. **Immutability and typing:** use Pydantic v2 models (`extra="forbid"`) for policy and report; use dataclasses/NamedTuples for internal results.
4. **Determinism:** no dependence on dict/set ordering for outputs; sort explicitly. Slice IDs are stable hashes of canonical definitions.
5. **Error handling:** raise typed exceptions (`ReleaseGateError` subclasses: `DataValidationError`, `PolicyError`, `ComputationError`). CLI maps them to exit codes per PROJECT_DETAIL §7.4. Messages must be actionable (what is wrong, where, how to fix).
6. **Performance:** vectorize with NumPy; avoid per-row Python loops over large data; cache depth-1 masks. Add a benchmark before optimizing, and record results in an ADR or `docs/`.
7. **Logging:** use the `logging` module in library code (no `print`). CLI handles user-facing output.
8. **Privacy:** never log or print raw data rows or feature values beyond slice definitions and aggregates. No telemetry. No network calls in `core`.
9. **Style:** keep functions small (< ~50 lines), clear names, no dead code, no commented-out code, no TODOs without an issue/`docs/ideas.md` entry.
10. **HTML/Markdown reports:** escape all user-derived strings (slice values, column names).

---

## 8. Web (M5+) rules

1. Run the **same** `releasegate` wheel inside Pyodide in a Web Worker. Do not re-implement stats in JavaScript.
2. Pin Pyodide to an exact version; load assets with SRI or self-host. Record in an ADR.
3. User data MUST NOT leave the browser: no fetch/XHR/WebSocket with user data; strict CSP (`connect-src` limited to same-origin and the Pyodide asset origin). Add a Playwright test that fails if any network request occurs after the run starts besides allowed asset loads.
4. Typed worker message protocol exactly as in PROJECT_DETAIL §14.4.
5. Never use `innerHTML` with user-derived content. Escape or use framework text nodes.
6. Accessibility: keyboard navigation, ARIA labels on interactive elements, do not rely on color alone for verdicts.
7. Show limits clearly (file size/cells) and fail gracefully with guidance to use the CLI.
8. Deployment only through `pages.yml` from `main`. No manual deploys.

---

## 9. Learning and communication rules (the owner is learning MLOps)

1. After every task, report in chat using this template:
   ```
   DONE: <what>
   FILES: <list>
   WHY: <1–3 sentences on design choice>
   VERIFY: <exact commands to run>
   COMMIT: <hash + message> (pushed: yes/no)
   NEXT: <next task>
   ```
2. At the end of each milestone, add `docs/learning/M<N>.md` containing:
   - **Concepts used** (plain-language explanation, e.g. "what is McNemar's test and why paired?"),
   - **How to break it** (3 deliberate experiments the owner can try, with expected failure),
   - **Interview questions** this milestone prepares for (3–5) with short answer outlines.
3. **REVIEW-REQUIRED files:** `core/stats.py`, `core/policy.py`, `core/slicing.py` (and `action.yml`, Terraform/K8s files in later phases) are files the owner must hand-review. After writing them, add a header comment `# REVIEW-REQUIRED: owner to verify against docs/statistics.md` and list them in `PROGRESS.md` under "Awaiting owner review". Do not mark the milestone complete until the owner confirms or explicitly waives review.
4. Never say "done" without having actually run the gates and tests in this session and shown their result summary.
5. When something fails, show the real error, your diagnosis, and the fix. Do not hide failures or claim success by reducing scope.
6. Keep explanations concise and concrete; no marketing language.

---

## 10. `PROGRESS.md` format (maintained by the agent)

```
# Progress

## Current milestone: M<N> — <name>
Status: in progress | blocked | awaiting review | done

## Done
- [x] <task> — commit <short hash>

## In progress
- [ ] <task>

## Awaiting owner review
- core/stats.py (since <date/commit>)

## Open questions / blockers
- <question>

## Decisions log
- ADR-0001: <title> — <one line>
```
Update it in every milestone-related commit.

---

## 11. CI/CD and release rules

1. Every workflow must use **least-privilege** `permissions:` blocks, pin third-party actions by commit SHA, and never print secrets.
2. Required checks on `main` (document branch protection steps for the owner in `docs/runbook.md`): CI (lint, typecheck, tests), web smoke (from M5).
3. Releases: tag `vX.Y.Z` → `release.yml` builds sdist/wheel → publishes to PyPI via **trusted publishing (OIDC)**; no API tokens in the repo. If PyPI is not set up, stop at building artifacts and tell the owner what to configure.
4. The GitHub Action (`action.yml`) is tested in a workflow within this repo (using `uses: ./`) against the demo data for both a PASS and a FAIL case (expected exit codes asserted).
5. `CHANGELOG.md` updated for every tagged release.
6. Enable/document Dependabot for pip, npm, and GitHub Actions.

---

## 12. When to stop and ask the owner

Stop and ask (with options and a recommendation) when:
- The spec is ambiguous, contradictory, or impossible as written.
- A required dependency is unavailable in Pyodide or has an incompatible license.
- A statistical choice is not covered by the spec or `docs/statistics.md`.
- You need credentials, a remote URL, PyPI/GitHub settings, or any account action.
- Tests reveal that an assumption in the spec may be wrong (e.g. false-positive rate above tolerance).
- You are about to delete files, rewrite history, or change a public API/report schema.
- A task will take significantly more effort than the milestone estimate.

Do **not** stop to ask about naming, formatting, internal helper structure, or other trivial decisions.

---

## 13. Milestone gate checklist (must be fully ticked before tagging)

- [ ] All acceptance criteria for the milestone in PROJECT_DETAIL §20 are met and demonstrated.
- [ ] `make format lint typecheck test` pass; CI green on `main`.
- [ ] Coverage thresholds satisfied.
- [ ] New/changed behavior documented (README/docs/ADR).
- [ ] `CHANGELOG.md` and `PROGRESS.md` updated.
- [ ] REVIEW-REQUIRED files listed and owner review confirmed/waived.
- [ ] `docs/learning/M<N>.md` written.
- [ ] No secrets, large files, or stray artifacts in the repo (`git status` clean, `git ls-files` sanity check).
- [ ] Tag created and pushed (if remote exists).
- [ ] Final chat report using the §9 template.

---

## 14. Anti-patterns (never do these)

- Declaring statistical results "correct" without reference tests or simulations.
- Skipping multiple-comparison correction or using unadjusted p-values for gating.
- Using `eval`, `exec`, or `pandas.eval` on policy expressions.
- Adding network calls, telemetry, or data upload to `core` or the web app.
- Committing generated reports containing real data, or hardcoding absolute paths.
- Making tests pass by loosening tolerances without an ADR and owner approval.
- Hiding failures, skipping gates, or force-pushing to rewrite history.
- Building features from the "Later" list before the current milestone is tagged.
- Leaving uncommitted or unpushed work at the end of a session.
- Inventing results for README claims. Every number in the README must come from a committed experiment script and result file.
