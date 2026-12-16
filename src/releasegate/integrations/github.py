"""GitHub Pull Request comment upsert helper for ReleaseGate."""

from __future__ import annotations

import argparse
import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

REPORT_MARKER = "<!-- releasegate-report -->"


def find_existing_comment_id(
    comments: list[dict[str, Any]],
    marker: str = REPORT_MARKER,
) -> int | None:
    """Return the ID of the first comment containing ``marker``, or ``None``."""
    for comment in comments:
        body = comment.get("body")
        if isinstance(body, str) and marker in body:
            cid = comment.get("id")
            if isinstance(cid, int):
                return cid
    return None


def _github_request(
    url: str,
    *,
    method: str,
    token: str,
    payload: dict[str, Any] | None = None,
) -> Any:
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "releasegate-action",
    }
    data: bytes | None = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload).encode("utf-8")

    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw = resp.read().decode("utf-8")
        return json.loads(raw) if raw else {}


def upsert_pr_comment(
    repo: str,
    pr_number: int,
    body: str,
    token: str,
    *,
    api_base: str = "https://api.github.com",
    marker: str = REPORT_MARKER,
) -> tuple[str, int]:
    """Create or update the ReleaseGate PR comment identified by ``marker``.

    Args:
        repo: ``owner/name`` repository slug.
        pr_number: Pull request number.
        body: Markdown report body (should start with ``marker``).
        token: GitHub token with ``pull-requests: write`` permission.
        api_base: GitHub API base URL (override for testing or GHES).
        marker: Hidden HTML marker used to find the existing bot comment.

    Returns:
        Tuple of ``("updated" | "created", comment_id)``.
    """
    base = api_base.rstrip("/")
    list_url = f"{base}/repos/{repo}/issues/{pr_number}/comments?per_page=100"
    comments = _github_request(list_url, method="GET", token=token)
    if not isinstance(comments, list):
        comments = []

    existing_id = find_existing_comment_id(comments, marker=marker)
    if existing_id is not None:
        patch_url = f"{base}/repos/{repo}/issues/comments/{existing_id}"
        res = _github_request(patch_url, method="PATCH", token=token, payload={"body": body})
        return "updated", int(res.get("id", existing_id))

    post_url = f"{base}/repos/{repo}/issues/{pr_number}/comments"
    res = _github_request(post_url, method="POST", token=token, payload={"body": body})
    return "created", int(res["id"])


def main() -> None:
    """CLI entrypoint used by ``action.yml`` to upsert PR comments."""
    parser = argparse.ArgumentParser(description="Upsert ReleaseGate PR comment.")
    parser.add_argument("--repo", required=True)
    parser.add_argument("--pr", type=int, required=True)
    parser.add_argument("--report-md", type=Path, required=True)
    parser.add_argument(
        "--api-base", default=os.environ.get("GITHUB_API_URL", "https://api.github.com")
    )
    args = parser.parse_args()

    token = os.environ.get("GITHUB_TOKEN", "")
    if not token:
        raise SystemExit("GITHUB_TOKEN environment variable is required to comment on PRs.")

    body = args.report_md.read_text(encoding="utf-8")
    action, cid = upsert_pr_comment(
        args.repo,
        args.pr,
        body,
        token,
        api_base=args.api_base,
    )
    print(f"ReleaseGate PR comment {action} (id={cid}).")


if __name__ == "__main__":
    main()
