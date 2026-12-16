"""Integration tests for GitHub PR comment upsert against a local mock API."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any

from releasegate.integrations.github import (
    REPORT_MARKER,
    find_existing_comment_id,
    upsert_pr_comment,
)


class _MockGitHubState:
    def __init__(self) -> None:
        self.comments: list[dict[str, Any]] = []
        self.requests: list[tuple[str, str, dict[str, Any] | None]] = []
        self.next_id = 100


def _start_mock_server(state: _MockGitHubState) -> tuple[HTTPServer, str]:
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return

        def do_GET(self) -> None:
            state.requests.append(("GET", self.path, None))
            body = json.dumps(state.comments).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            state.requests.append(("POST", self.path, payload))
            cid = state.next_id
            state.next_id += 1
            comment = {"id": cid, "body": payload["body"]}
            state.comments.append(comment)
            self.send_response(201)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(comment).encode("utf-8"))

        def do_PATCH(self) -> None:
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            state.requests.append(("PATCH", self.path, payload))
            cid = int(self.path.rsplit("/", 1)[-1])
            for c in state.comments:
                if c["id"] == cid:
                    c["body"] = payload["body"]
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"id": cid, "body": payload["body"]}).encode("utf-8"))

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address
    return server, f"http://{host}:{port}"


def test_find_existing_comment_id() -> None:
    """Finds comment containing hidden releasegate marker or returns None."""
    assert find_existing_comment_id([{"id": 1, "body": "unrelated"}]) is None
    assert (
        find_existing_comment_id(
            [
                {"id": 1, "body": "lgtm"},
                {"id": 42, "body": f"{REPORT_MARKER}\n## ReleaseGate Verdict: PASS"},
            ]
        )
        == 42
    )


def test_upsert_pr_comment_creates_then_updates() -> None:
    """First call creates a comment via POST; second call updates via PATCH."""
    state = _MockGitHubState()
    server, base_url = _start_mock_server(state)
    try:
        action1, cid1 = upsert_pr_comment(
            "sahilll05/ReleaseGate",
            7,
            f"{REPORT_MARKER}\nfirst report",
            "dummy-token",
            api_base=base_url,
        )
        assert action1 == "created"
        assert cid1 == 100
        assert len(state.comments) == 1

        action2, cid2 = upsert_pr_comment(
            "sahilll05/ReleaseGate",
            7,
            f"{REPORT_MARKER}\nupdated report",
            "dummy-token",
            api_base=base_url,
        )
        assert action2 == "updated"
        assert cid2 == 100
        assert len(state.comments) == 1
        assert "updated report" in state.comments[0]["body"]
        assert any(method == "PATCH" for method, _, _ in state.requests)
    finally:
        server.shutdown()
        server.server_close()
