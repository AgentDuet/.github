# AgentDuet engineering policy for public repositories

Every public repository in the AgentDuet organization follows this policy. Most of our code is
written with AI coding agents, so the policy assumes any change may contain confident-looking
mistakes, and makes a human accountable for every merge.

Contributors: the short, practical version is [CONTRIBUTOR_GUIDE.md](CONTRIBUTOR_GUIDE.md).

This file is the human-readable version. What is enforced lives next to it in this repository:
[`rulesets/`](rulesets), [`.github/workflows/`](.github/workflows) and
[`enforcer/config.json`](enforcer/config.json). The policy enforcer checks every public repository
daily and reports or fixes drift.

## 1. Every change goes through a pull request

On each repository's default branch:

- Direct pushes, force pushes and branch deletion are blocked.
- A pull request needs **1 approving review from a human**. Approvals are dismissed when new
  commits are pushed, and the most recent push must be approved by someone other than its author.
- Changes to `.github/`, `CODEOWNERS` and dependency files (`go.mod`, `pyproject.toml`,
  `package.json`, lockfiles, `Dockerfile`) need a **code owner's** review: the `principal` team.
- All review conversations, including the AI review's, must be resolved.
- History stays linear: squash or rebase merges only.
- Every required check (section 2) must pass on a branch that is up to date with the default branch.
- CodeQL must report no high or critical security alerts and no errors.
- Release tags (`v*`) cannot be moved or deleted.

**Bypass:** only organization admins, only through a pull request, and only in an emergency. Each
use is visible in the repository's rule insights. Nobody else, including teams and apps, may bypass.

## 2. Required checks

Each repository carries three small caller workflows, managed by the enforcer:

| Check | What it does |
|---|---|
| `policy / build-test` | Builds and tests: Go (`go build`, `go test -race`), Python (`uv` or `pip`, `pytest`), Node (`npm test`, `tsc`). Repositories without tests at least compile. |
| `policy / lint` | Bug-class lint: `ruff` (syntax errors, undefined names), `go vet`, `staticcheck`. |
| `policy / vuln` | Dependency review: blocks new dependencies with high or critical CVEs and shows each new dependency's OpenSSF Scorecard. `govulncheck` for Go. |
| `policy / secrets` | `gitleaks` on the pull request's commits. |
| `policy / workflow-security` | `actionlint` and `zizmor` on changed workflows and actions. |
| `gate / pr-hygiene` | At most 1,000 changed lines (lockfiles and generated code excluded); code changes must come with test changes. |
| `agentduet/ai-review` | Gemini review of the diff, a minute or so after the other checks. Posts inline comments; **fails on critical findings**. |

A repository's own checks (for example `DCO`, or its own test matrix) stay required as well.

## 3. AI review

- Runs on every non-draft pull request and again on each push. Comments repeat only for new findings.
- Looks for bugs, security and privacy problems, concurrency issues, error handling, breaking API
  changes, suspicious dependencies, and **AI-agent artifacts**: calls to APIs that don't exist,
  placeholder logic, tests that assert nothing, and changes unrelated to the pull request.
- Repository maintainers can add guidance in `.github/ai-review.md` on the default branch.
- **Pull requests from forks** are reviewed only after an org lead (admin) has read the diff and added the
  `ai-review` label. Until then the status fails.
- It runs after the other checks, as a separate workflow from the default branch, and reports
  the commit status `agentduet/ai-review`.
- It never runs the pull request's code and has no tools: it reads the diff through the API and
  posts comments. Its output is advice; a human still approves.

## 4. Overrides

Overrides are labels, and they count only when a person with **admin** role on the repository
applied them: in practice the `principal` team (org leads). Labels added by bots, AI agents, or
people with maintain or write access (including `agentduet-dev`) are ignored.

| Label | Effect |
|---|---|
| `ai-review-override` | Accepts the AI review's blocking findings (false positives). |
| `ai-review` | Runs the AI review on a pull request from a fork. |
| `large-pr` | Accepts a pull request over the size limit. |
| `no-tests-needed` | Accepts a code change without test changes. |

## 5. Security and privacy

- **Secrets:** secret scanning with push protection is on for every public repository. Secrets
  never go in code, tests, fixtures or pull request descriptions. A leaked secret is rotated
  first, then removed.
- **What is sent to the AI model:** the pull request's title, description and diff. Lockfiles,
  generated code, and files that may hold secrets (`.env*`, keys, certificates, credential files)
  are never sent, and values that look like keys or tokens are masked first. Diffs over 3,000
  lines are not sent. Nothing from private repositories goes through the public-repository key.
- **Personal data:** no customer data, call recordings, transcripts or phone numbers in
  repositories, test fixtures, logs or issues. Use synthetic data.
- **Workflows:** default token permissions are read-only; each job asks for what it needs.
  Pull request code runs only on `pull_request`, with a read-only token and no secrets. The AI
  review needs the Gemini key, so it runs afterwards on `workflow_run` from the default branch,
  and never checks out or runs pull request code. `pull_request_target` is not used (GitHub blocks
  it in public repositories by default).
  Only GitHub-owned, verified-creator and explicitly allowed actions can run. Workflows from
  outside contributors need a maintainer's approval before they run. Self-hosted runners are disabled.
- **Changes to workflows:** a pull request's own workflows run on `pull_request`, so a change
  under `.github/` could weaken or imitate a check before anyone reviews it. That is why
  `.github/` needs a code owner's review: read workflow changes line by line before approving.
- **Dependencies:** every new dependency is named in the pull request description with the
  reason it's needed. Dependabot keeps dependencies and action versions current, waiting 7 days
  after a release before proposing it.
- **Vulnerabilities:** reported privately, as each repository's `SECURITY.md` describes.

## 6. Working with AI coding agents

- The person who opens or approves a pull request is accountable for every line in it, whoever
  or whatever wrote it. Read the diff before you approve it.
- Say in the pull request when an AI agent wrote the change, and which one.
- Keep pull requests small and focused on one change. Agents drift; small diffs make that visible.
- Behaviour changes need tests that would fail without the change.
- Agents must not change `.github/`, CI or dependency files to get a check to pass. Fix the cause.
- Commits carry a DCO sign-off (`git commit -s`).

## 7. New and newly public repositories

The enforcer picks up a repository within a day of it becoming public. It enables Actions and
the AI review key, attaches the org security configuration, applies the rulesets, and opens a
pull request adding the policy workflows, `CODEOWNERS` and `dependabot.yml`. The policy checks
become required once that pull request is merged.

## Open items

- **Pin actions to commit SHAs.** Workflows still reference actions by tag. Once every
  repository's workflows are pinned, enable "Require actions to be pinned to a full-length commit
  SHA" for the organization and remove the `unpinned-uses` exception in [`zizmor.yml`](zizmor.yml).
