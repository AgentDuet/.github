#!/usr/bin/env python3
"""AgentDuet policy enforcer: applies the policy to every public repository in the org.

  enforce.py                  report drift only (changes nothing)
  enforce.py --apply          fix drift: Actions access, AI-review secret access, security
                              configuration, rulesets; open a pull request for missing or changed files
  --repo NAME                 only this repository
  --prune-legacy              with --apply: delete other rulesets on the default branch
  --issue                     create, update or close the drift-report issue in the policy repository

GH_TOKEN: a token with org administration (the enforcer GitHub App, or an org owner's token).
ISSUE_TOKEN: token for the drift issue (defaults to GH_TOKEN).
ENFORCER_COMMIT_AUTHOR: "Name <email>" for the enforcer's commits and their DCO sign-off.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import GitHub, GitHubError, write_summary  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ACTIONS_APP_ID = 15368  # GitHub Actions: required checks must come from Actions, not any status poster
# Check runs from the policy and PR-gate workflows, and the commit status set by the AI review.
POLICY_CHECKS = [
    "policy / build-test", "policy / lint", "policy / vuln", "policy / secrets",
    "policy / workflow-security", "gate / pr-hygiene", "agentduet/ai-review",
]
CALLERS = {
    ".github/workflows/agentduet-policy.yml": "templates/workflows/agentduet-policy.yml",
    ".github/workflows/agentduet-pr-gate.yml": "templates/workflows/agentduet-pr-gate.yml",
    ".github/workflows/agentduet-ai-review.yml": "templates/workflows/agentduet-ai-review.yml",
}
ISSUE_TITLE = "Policy drift report"


def read(rel: str) -> str:
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


def comparable(ruleset: dict) -> dict:
    """The ruleset as GitHub returns it: GitHub stores the OrganizationAdmin bypass actor without
    an actor_id, so comparing ours (actor_id 1) would report drift on every run."""
    out = json.loads(json.dumps(ruleset))
    for actor in out.get("bypass_actors") or []:
        if actor.get("actor_type") == "OrganizationAdmin":
            actor.pop("actor_id", None)
    return out


def subset(want, have) -> bool:
    """True if everything in `want` is present in `have` (GitHub adds defaults we don't set)."""
    if isinstance(want, dict):
        return isinstance(have, dict) and all(subset(v, have.get(k)) for k, v in want.items())
    if isinstance(want, list):
        if not isinstance(have, list) or len(want) != len(have):
            return False
        remaining = list(have)
        for w in want:
            for i, h in enumerate(remaining):
                if subset(w, h):
                    remaining.pop(i)
                    break
            else:
                return False
        return True
    return want == have


class Enforcer:
    def __init__(self, gh: GitHub, cfg: dict, apply: bool, prune: bool):
        self.gh, self.cfg, self.apply, self.prune = gh, cfg, apply, prune
        self.org = cfg["org"]
        self.rows: list[tuple[str, str, str, str]] = []  # repo, item, status, detail
        self._actions_repos: set[str] | None = None
        self._secret_repos: set[str] | None = None

    # ---- helpers -------------------------------------------------------------------------
    def record(self, repo: str, item: str, ok: bool, detail: str = "", fixed: bool = False) -> None:
        status = "ok" if ok else ("fixed" if fixed else "drift")
        self.rows.append((repo, item, status, detail))

    def settings(self, name: str) -> dict:
        s = dict(self.cfg["defaults"])
        s.update(self.cfg["repos"].get(name, {}))
        return s

    def file(self, repo: str, path: str, ref: str) -> str | None:
        try:
            data = self.gh.get(f"/repos/{self.org}/{repo}/contents/{path}?ref={urllib.parse.quote(ref)}")
        except GitHubError as e:
            if e.status == 404:
                return None
            raise
        return base64.b64decode(data["content"]).decode("utf-8") if isinstance(data, dict) else None

    def root_names(self, repo: str, ref: str) -> set[str]:
        try:
            return {e["name"] for e in self.gh.get(f"/repos/{self.org}/{repo}/contents/?ref={ref}")}
        except GitHubError:
            return set()

    # ---- rendering ---------------------------------------------------------------------------
    def render_callers(self, s: dict) -> dict[str, str]:
        ref = self.cfg["policy_ref"]
        with_lines = []
        for key in ("python_version", "setup_command", "test_command"):
            if s.get(key):
                with_lines.append(f"      {key}: {json.dumps(s[key])}")
        # Packages the licence check accepts beyond the policy-wide ones (purls, e.g. a build tool
        # whose licence explicitly allows distributing what it builds).
        if s.get("licence_exceptions"):
            with_lines.append(f"      licence_exceptions: {json.dumps(', '.join(s['licence_exceptions']))}")
        values = {
            "{{POLICY_REF}}": ref,
            "{{POLICY_WITH}}": "\n".join(with_lines),
            "{{REQUIRE_TESTS}}": "true" if s["require_tests"] else "false",
            "{{MAX_CHANGED_LINES}}": str(int(s["max_changed_lines"])),
            "{{AI_FAIL_ON}}": s["ai_fail_on"],
        }
        out = {}
        for dest, tpl in CALLERS.items():
            text = read(tpl)
            for k, v in values.items():
                text = text.replace(k, v)
            out[dest] = text.rstrip("\n") + "\n"
        return out

    def render_dependabot(self, names: set[str]) -> str:
        ecosystems = ["github-actions"]
        if "go.mod" in names:
            ecosystems.append("gomod")
        if "uv.lock" in names:
            ecosystems.append("uv")
        elif names & {"pyproject.toml", "requirements.txt", "setup.py"}:
            ecosystems.append("pip")
        if "package.json" in names:
            ecosystems.append("npm")
        lines = [
            "# Created by AgentDuet/.github (edit freely). Keeps dependencies and action versions current.",
            "version: 2",
            "updates:",
        ]
        for eco in ecosystems:
            lines += [
                f"  - package-ecosystem: {eco}",
                "    directory: /",
                "    schedule:",
                "      interval: weekly",
                "    cooldown:",
                "      default-days: 7",
                "    open-pull-requests-limit: 5",
                "    groups:",
                f"      {eco}:",
                "        patterns: ['*']",
            ]
        return "\n".join(lines) + "\n"

    def desired_rulesets(self, s: dict, callers_present: bool, queue_ready: bool = False) -> list[dict]:
        branch = json.loads(read("rulesets/default-branch.json"))
        checks = [{"context": c} for c in s["extra_checks"]]
        if callers_present:
            checks += [{"context": c, "integration_id": ACTIONS_APP_ID} for c in POLICY_CHECKS]
        queue = callers_present and queue_ready
        if queue:
            # The queue tests each pull request on top of the latest default branch, so branches
            # no longer have to be brought up to date by hand.
            branch["rules"].append(json.loads(read("rulesets/merge-queue.json")))
        if checks:
            branch["rules"].append({
                "type": "required_status_checks",
                "parameters": {
                    "strict_required_status_checks_policy": not queue,
                    "do_not_enforce_on_create": False,
                    "required_status_checks": checks,
                },
            })
        return [branch, json.loads(read("rulesets/release-tags.json"))]

    # ---- checks ------------------------------------------------------------------------------
    def check_actions_enabled(self, repo: dict) -> None:
        if self._actions_repos is None:
            self._actions_repos = {
                r["name"] for r in self.gh.paginate(f"/orgs/{self.org}/actions/permissions/repositories")
            }
        # Two switches: the org's list of repositories allowed to run Actions, and the repository's
        # own setting. A repository that was private with Actions off keeps its own switch off when
        # it is added to the org's list (agentduet-team, 2026-12-09: no workflow ran after the flip).
        in_org = repo["name"] in self._actions_repos
        path = f"/repos/{self.org}/{repo['name']}/actions/permissions"
        on_repo = (self.gh.get(path) or {}).get("enabled") is True
        ok = in_org and on_repo
        if not ok and self.apply:
            if not in_org:
                self.gh.put(f"/orgs/{self.org}/actions/permissions/repositories/{repo['id']}")
            if not on_repo:
                self.gh.put(path, {"enabled": True})
        detail = "" if ok else "; ".join(
            d for d, bad in (("not allowed by the org", not in_org), ("off in the repository", not on_repo)) if bad)
        self.record(repo["name"], "Actions enabled", ok, f"Actions is disabled: {detail}" if detail else "",
                    fixed=self.apply)

    def check_private_vulnerability_reporting(self, repo: dict) -> None:
        """Procedure 3.7 requires it. The org security configuration doesn't always turn it on for a
        repository that becomes public (agentduet-team, 2026-12-09)."""
        path = f"/repos/{self.org}/{repo['name']}/private-vulnerability-reporting"
        ok = (self.gh.get(path) or {}).get("enabled") is True
        if not ok and self.apply:
            self.gh.put(path)
        self.record(repo["name"], "Private vulnerability reporting", ok, "" if ok else "off", fixed=self.apply)

    def check_secret(self, repo: dict) -> None:
        name = self.cfg["ai_review_secret"]
        if self._secret_repos is None:
            self._secret_repos = {
                r["name"] for r in self.gh.paginate(f"/orgs/{self.org}/actions/secrets/{name}/repositories")
            }
        ok = repo["name"] in self._secret_repos
        if not ok and self.apply:
            self.gh.put(f"/orgs/{self.org}/actions/secrets/{name}/repositories/{repo['id']}")
        self.record(repo["name"], f"{name} access", ok, "" if ok else "repository cannot use the key", fixed=self.apply)

    def check_delete_branch_on_merge(self, repo: dict) -> None:
        """Merged pull request branches are deleted automatically: the merge queue doesn't delete
        them, and `gh pr merge --delete-branch` is refused where the queue is on."""
        path = f"/repos/{self.org}/{repo['name']}"
        value = self.gh.get(path).get("delete_branch_on_merge")  # the org listing omits it
        if value is None and not self.apply:
            # GitHub returns the merge settings only to a token that can change them; the
            # read-only drift report can't see this one, so it doesn't report it.
            return
        ok = value is True
        if not ok and self.apply:
            self.gh.patch(path, {"delete_branch_on_merge": True})
        self.record(repo["name"], "Delete merged branches", ok,
                    "" if ok else "head branches are kept after merging", fixed=self.apply)

    def check_security_config(self, repo: dict) -> None:
        want = self.cfg["security_configuration_id"]
        try:
            current = (self.gh.get(f"/repos/{self.org}/{repo['name']}/code-security-configuration") or {})
            have = (current.get("configuration") or {}).get("id")
        except GitHubError as e:
            if e.status not in (204, 404):
                raise
            have = None
        ok = have == want
        if not ok and self.apply:
            self.gh.post(
                f"/orgs/{self.org}/code-security/configurations/{want}/attach",
                {"scope": "selected", "selected_repository_ids": [repo["id"]]},
            )
        self.record(repo["name"], "Security configuration", ok,
                    "" if ok else f"attached: {have}, expected {want}", fixed=self.apply)

    def check_files(self, repo: dict, s: dict, ref: str) -> bool:
        """Returns True if all the caller workflows exist on the default branch."""
        name = repo["name"]
        if not s["manage_files"]:
            present = all(self.file(name, p, ref) is not None for p in CALLERS)
            self.record(name, "Policy workflows", present, "files not managed; checked presence only")
            return present

        names = self.root_names(name, ref)
        wanted: dict[str, str] = {}
        present = True
        for path, text in self.render_callers(s).items():
            current = self.file(name, path, ref)
            present &= current is not None
            if current != text:
                wanted[path] = text
        codeowners = any(self.file(name, p, ref) is not None for p in (".github/CODEOWNERS", "CODEOWNERS", "docs/CODEOWNERS"))
        if not codeowners:
            wanted[".github/CODEOWNERS"] = read("templates/CODEOWNERS").replace("{{OWNERS}}", self.cfg["codeowners"])
        if self.file(name, ".github/dependabot.yml", ref) is None and self.file(name, ".github/dependabot.yaml", ref) is None:
            wanted[".github/dependabot.yml"] = self.render_dependabot(names)

        if not wanted:
            self.record(name, "Policy files", True)
            return present
        detail = "missing or changed: " + ", ".join(f"`{p}`" for p in wanted)
        if self.apply:
            url = self.open_sync_pr(repo, ref, wanted)
            detail += f" → {url}"
        self.record(name, "Policy files", False, detail, fixed=False)
        return present

    def open_sync_pr(self, repo: dict, base: str, files: dict[str, str]) -> str:
        name, branch = repo["name"], self.cfg["sync_branch"]
        r = f"/repos/{self.org}/{name}"
        base_sha = self.gh.get(f"{r}/git/ref/heads/{urllib.parse.quote(base)}")["object"]["sha"]
        open_prs = self.gh.get(f"{r}/pulls?state=open&head={self.org}:{urllib.parse.quote(branch)}")
        try:
            self.gh.get(f"{r}/git/ref/heads/{branch}")
            if not open_prs:  # stale branch from a closed PR: start again from the default branch
                self.gh.patch(f"{r}/git/refs/heads/{branch}", {"sha": base_sha, "force": True})
        except GitHubError as e:
            if e.status != 404:
                raise
            self.gh.post(f"{r}/git/refs", {"ref": f"refs/heads/{branch}", "sha": base_sha})
        author = commit_author(self.cfg)
        for path, text in files.items():
            body = {
                "message": f"Apply AgentDuet policy: {path}" + (
                    f"\n\nSigned-off-by: {author['name']} <{author['email']}>" if author else ""
                ),
                "content": base64.b64encode(text.encode()).decode(),
                "branch": branch,
            }
            if author:
                body["author"] = author
                body["committer"] = author
            try:
                existing = self.gh.get(f"{r}/contents/{path}?ref={urllib.parse.quote(branch)}")
                if base64.b64decode(existing["content"]).decode("utf-8") == text:
                    continue
                body["sha"] = existing["sha"]
            except GitHubError as e:
                if e.status != 404:
                    raise
            self.gh.put(f"{r}/contents/{path}", body)
        if open_prs:
            return open_prs[0]["html_url"]
        pr = self.gh.post(f"{r}/pulls", {
            "title": "Apply the AgentDuet policy",
            "head": branch,
            "base": base,
            "body": (
                "Opened by the AgentDuet policy enforcer.\n\n"
                "Adds or restores the files every public AgentDuet repository needs:\n\n"
                + "\n".join(f"- `{p}`" for p in files)
                + "\n\nOnce the `agentduet-*` workflows are on the default branch, the enforcer makes "
                "their checks required. See [POLICY.md](https://github.com/AgentDuet/.github/blob/main/POLICY.md)."
            ),
        })
        return pr["html_url"]

    def queue_ready(self, name: str, s: dict, ref: str) -> bool:
        """The merge queue is wanted, and the policy callers on the default branch run on its
        test commits. Repositories whose own required checks (extra_checks) don't run on
        merge_group set "merge_queue": false, or the queue would wait for them forever."""
        if not s["merge_queue"]:
            return False
        for path in (".github/workflows/agentduet-policy.yml", ".github/workflows/agentduet-pr-gate.yml"):
            text = self.file(name, path, ref)
            if text is None or not re.search(r"^\s+merge_group:", text, re.MULTILINE):
                return False
        return True

    def check_rulesets(self, repo: dict, s: dict, callers_present: bool, default_branch: str) -> None:
        name = repo["name"]
        r = f"/repos/{self.org}/{name}"
        existing = {}
        for summary in self.gh.paginate(f"{r}/rulesets?includes_parents=false"):
            existing[summary["name"]] = self.gh.get(f"{r}/rulesets/{summary['id']}")
        queue = callers_present and self.queue_ready(name, s, default_branch)
        for want in self.desired_rulesets(s, callers_present, queue):
            have = existing.pop(want["name"], None)
            expected = comparable(want)
            if have is not None and "bypass_actors" not in have and not self.apply:
                # GitHub returns bypass_actors only to a token that can edit the ruleset; the
                # read-only drift report compares everything else.
                expected.pop("bypass_actors", None)
            ok = have is not None and subset(expected, {k: have.get(k) for k in expected})
            if not ok and self.apply:
                if have:
                    self.gh.put(f"{r}/rulesets/{have['id']}", want)
                else:
                    self.gh.post(f"{r}/rulesets", want)
            detail = "" if ok else ("missing" if have is None else "differs from rulesets/*.json")
            if want["target"] == "branch" and not callers_present:
                detail = (detail + "; " if detail else "") + "policy checks not required until the policy workflows are merged"
            self.record(name, f"Ruleset `{want['name']}`", ok, detail, fixed=self.apply)
        for legacy in existing.values():
            if legacy.get("target") == "push":
                continue
            if self.apply and self.prune:
                self.gh.delete(f"{r}/rulesets/{legacy['id']}")
                self.record(name, f"Legacy ruleset `{legacy['name']}`", False, "deleted", fixed=True)
            else:
                self.record(name, f"Legacy ruleset `{legacy['name']}`", False,
                            "not managed by the policy; removed with --apply --prune-legacy")

    # ---- run ---------------------------------------------------------------------------------
    def run(self, only: str | None) -> None:
        repos = [
            r for r in self.gh.paginate(f"/orgs/{self.org}/repos?type=public")
            if not r["archived"] and not r["fork"] and r["name"] not in self.cfg["exclude_repos"]
            and (only is None or r["name"] == only)
        ]
        if only and not repos:
            raise SystemExit(f"{only} is not a public, active repository in {self.org}")
        for repo in sorted(repos, key=lambda r: r["name"]):
            name, ref = repo["name"], repo["default_branch"]
            s = self.settings(name)
            if repo.get("size", 0) == 0 and not self.root_names(name, ref):
                self.record(name, "Repository", False, "empty repository: skipped")
                continue
            for step in (self.check_actions_enabled, self.check_secret, self.check_security_config,
                         self.check_delete_branch_on_merge, self.check_private_vulnerability_reporting):
                try:
                    step(repo)
                except GitHubError as e:
                    self.record(name, step.__name__, False, f"error: {e}")
            try:
                callers = self.check_files(repo, s, ref)
                self.check_rulesets(repo, s, callers, ref)
            except GitHubError as e:
                self.record(name, "Files and rulesets", False, f"error: {e}")

    def report(self) -> tuple[str, bool]:
        drift = [row for row in self.rows if row[2] != "ok"]
        mode = "apply" if self.apply else "report only"
        lines = [
            f"# {ISSUE_TITLE}",
            "",
            f"Mode: **{mode}** · repositories: {len({r[0] for r in self.rows})} · "
            f"items needing attention: **{sum(1 for r in drift if r[2] == 'drift')}**",
            "",
        ]
        if drift:
            lines += ["| Repository | Item | Status | Detail |", "|---|---|---|---|"]
            lines += [f"| {r} | {i} | {st} | {d} |" for r, i, st, d in drift]
        else:
            lines.append("✅ Every public repository follows the policy.")
        ok_repos = sorted({r[0] for r in self.rows} - {r[0] for r in drift})
        if ok_repos:
            lines += ["", "Fully compliant: " + ", ".join(ok_repos)]
        return "\n".join(lines), any(r[2] == "drift" for r in drift)


def commit_author(cfg: dict) -> dict | None:
    """Author (and DCO sign-off) for the enforcer's commits: ENFORCER_COMMIT_AUTHOR="Name <email>",
    else commit_author in the config. Without one, commits carry no sign-off and fail DCO."""
    value = os.environ.get("ENFORCER_COMMIT_AUTHOR", "").strip()
    if value:
        m = re.fullmatch(r"(.+?)\s*<([^<>\s]+@[^<>\s]+)>", value)
        if not m:
            raise SystemExit(f'ENFORCER_COMMIT_AUTHOR must look like "Name <email>", got: {value!r}')
        return {"name": m.group(1).strip(), "email": m.group(2)}
    return cfg.get("commit_author")


def update_issue(token: str, cfg: dict, body: str, drift: bool) -> None:
    gh = GitHub(token)
    repo = f"{cfg['org']}/{cfg['policy_repo']}"
    issues = [
        i for i in gh.paginate(f"/repos/{repo}/issues?state=open")
        if i["title"] == ISSUE_TITLE and "pull_request" not in i
    ]
    issue = issues[0] if issues else None
    if drift and issue:
        gh.patch(f"/repos/{repo}/issues/{issue['number']}", {"body": body})
    elif drift:
        gh.post(f"/repos/{repo}/issues", {"title": ISSUE_TITLE, "body": body})
    elif issue:
        gh.patch(f"/repos/{repo}/issues/{issue['number']}", {"body": body, "state": "closed"})


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--prune-legacy", action="store_true")
    ap.add_argument("--repo")
    ap.add_argument("--issue", action="store_true")
    args = ap.parse_args()

    token = os.environ.get("GH_TOKEN")
    if not token:
        raise SystemExit("GH_TOKEN is required (the enforcer app's token, or an org owner's token)")
    cfg = json.loads(read("enforcer/config.json"))
    enforcer = Enforcer(GitHub(token), cfg, args.apply, args.prune_legacy)
    enforcer.run(args.repo)
    body, drift = enforcer.report()
    write_summary(body)
    if args.issue:
        update_issue(os.environ.get("ISSUE_TOKEN") or token, cfg, body, drift)
    sys.exit(1 if drift and not args.apply else 0)


if __name__ == "__main__":
    main()
