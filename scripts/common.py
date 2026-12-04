"""Shared helpers for the AgentDuet policy scripts. Standard library only."""

from __future__ import annotations

import json
import os
import re
import sys
import urllib.error
import urllib.request

API = os.environ.get("GITHUB_API_URL", "https://api.github.com")
BOT_LOGIN = "github-actions[bot]"

# Lockfiles, vendored and generated code: not reviewed and not counted towards PR size.
GENERATED = re.compile(
    r"(^|/)(vendor|node_modules|dist|build|\.venv|__pycache__)/"
    r"|\.min\.(js|css)$|\.map$"
    r"|(^|/)(uv\.lock|poetry\.lock|Pipfile\.lock|package-lock\.json|yarn\.lock|pnpm-lock\.yaml"
    r"|go\.sum|Cargo\.lock|composer\.lock)$"
    r"|_pb2(_grpc)?\.pyi?$|\.pb\.go$|(^|/)zz_generated[^/]*\.go$"
)

# Files whose contents are never sent to the AI model.
SENSITIVE = re.compile(
    r"(^|/)\.env($|\.)|\.(pem|key|p12|pfx|jks|keystore|crt|der|asc|gpg)$"
    r"|(^|/)id_(rsa|dsa|ecdsa|ed25519)"
    r"|(^|/)[^/]*(credential|secret)s?[^/]*\.(json|ya?ml|toml|ini|txt|cfg|conf)$"
    r"|(^|/)\.(npmrc|pypirc|netrc|git-credentials)$",
    re.IGNORECASE,
)

# Values that look like credentials are masked in any text sent to the AI model.
_SECRET_PATTERNS = [
    (re.compile(r"\b(AKIA|ASIA)[0-9A-Z]{16}\b"), "[REDACTED]"),
    (re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b|\bgithub_pat_[A-Za-z0-9_]{40,}\b"), "[REDACTED]"),
    (re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b"), "[REDACTED]"),
    (re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}\b"), "[REDACTED]"),
    (re.compile(r"\bsk-(?:proj-|ant-)?[A-Za-z0-9_\-]{20,}\b"), "[REDACTED]"),
    (re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"), "[REDACTED JWT]"),
    (
        re.compile(
            r"(?i)\b((?:api[_-]?key|secret|token|passw(?:or)?d|auth[_-]?key|private[_-]?key)[\w.-]*"
            r"\s*[:=]\s*)(['\"])[^'\"\s]{8,}\2"
        ),
        r"\1\2[REDACTED]\2",
    ),
]


def redact(text: str) -> str:
    for pattern, replacement in _SECRET_PATTERNS:
        text = pattern.sub(replacement, text)
    return text


def neutralize(text: str, limit: int = 4000) -> str:
    """Make model-written text safe to post: no @mentions, bounded length."""
    text = re.sub(r"@(?=[A-Za-z0-9])", "@​", str(text or ""))
    return text if len(text) <= limit else text[:limit] + " …"


class GitHubError(Exception):
    def __init__(self, status: int, body: str):
        super().__init__(f"GitHub API {status}: {body}")
        self.status = status
        self.body = body


class GitHub:
    def __init__(self, token: str | None):
        self.token = token

    def request(self, method: str, path: str, body=None):
        url = path if path.startswith("http") else API + path
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url, data=data, method=method)
        req.add_header("Accept", "application/vnd.github+json")
        req.add_header("X-GitHub-Api-Version", "2022-11-28")
        req.add_header("User-Agent", "agentduet-policy")
        if self.token:
            req.add_header("Authorization", f"Bearer {self.token}")
        if data is not None:
            req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                raw = resp.read()
                return (json.loads(raw) if raw else None), resp.headers.get("Link", "")
        except urllib.error.HTTPError as e:
            raise GitHubError(e.code, e.read().decode(errors="replace")[:600]) from None

    def get(self, path: str):
        return self.request("GET", path)[0]

    def post(self, path: str, body):
        return self.request("POST", path, body)[0]

    def put(self, path: str, body=None):
        return self.request("PUT", path, body if body is not None else {})[0]

    def patch(self, path: str, body):
        return self.request("PATCH", path, body)[0]

    def delete(self, path: str):
        return self.request("DELETE", path)[0]

    def paginate(self, path: str) -> list:
        url = f"{path}{'&' if '?' in path else '?'}per_page=100"
        items: list = []
        while url:
            data, link = self.request("GET", url)
            if isinstance(data, dict):  # e.g. {"total_count": n, "repositories": [...]}
                data = next((v for v in data.values() if isinstance(v, list)), [])
            items.extend(data or [])
            m = re.search(r'<([^>]+)>;\s*rel="next"', link or "")
            url = m.group(1) if m else None
        return items


def load_event() -> dict:
    with open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8") as f:
        return json.load(f)


def maintainer_applied(gh: GitHub, repo: str, number: int, label: str, labels: set[str]) -> str | None:
    """Login of the person who applied `label`, if it is on the PR and the last person who added it
    is a human with admin role on the repository. Bots, maintain and write users cannot override."""
    if label not in labels:
        return None
    actor = None
    for ev in gh.paginate(f"/repos/{repo}/issues/{number}/events"):
        if ev.get("event") == "labeled" and (ev.get("label") or {}).get("name") == label:
            actor = ev.get("actor")
    if not actor or actor.get("type") != "User":
        return None
    try:
        role = gh.get(f"/repos/{repo}/collaborators/{actor['login']}/permission").get("role_name")
    except GitHubError as e:
        print(f"::warning::Could not check {actor['login']}'s role for label '{label}': {e}")
        return None
    return actor["login"] if role == "admin" else None


def write_summary(markdown: str) -> None:
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(markdown + "\n")
    else:
        # Run locally, the output may not be UTF-8 (a Windows console or pipe defaults to cp1252),
        # and the reports use ✅ and ❌: printing them raised UnicodeEncodeError, so a clean
        # enforcer report crashed exactly when every repository was compliant.
        # hasattr first: stdout can be None (pythonw, a detached process), where print() is a no-op.
        stream = sys.stdout
        if hasattr(stream, "reconfigure") and (getattr(stream, "encoding", "") or "").lower().replace("-", "") != "utf8":
            stream.reconfigure(encoding="utf-8")
        print(markdown)


def die(message: str) -> None:
    print(f"::error::{message}")
    write_summary(f"❌ {message}")
    sys.exit(1)
