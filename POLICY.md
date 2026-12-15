# AgentDuet engineering policy for public repositories

Every public repository in the AgentDuet organization follows this policy. Most of our code is
written with AI coding agents, so the policy assumes any change may contain confident-looking
mistakes. Merging is automated: a pull request merges once every check and the Gemini review
pass. People step in only when the review reports a medium or worse finding, or a change touches
CI and policy files. The author stays accountable for every line.

Contributors: the short, practical version is [CONTRIBUTOR_GUIDE.md](CONTRIBUTOR_GUIDE.md).

This file is the human-readable version. What is enforced lives next to it in this repository:
[`rulesets/`](rulesets), [`.github/workflows/`](.github/workflows) and
[`enforcer/config.json`](enforcer/config.json). The policy enforcer applies them to a public
repository. A daily read-only job reports drift; an org admin fixes it, with their own token. No
app or stored credential can change a repository.

## 1. Every change goes through a pull request

On each repository's default branch:

- Direct pushes, force pushes and branch deletion are blocked.
- **No human approval** is needed: the required checks and the AI review (section 2) are the gate,
  and the author merges once they pass.
- Changes to `.github/` and `CODEOWNERS` need a **code owner's** approval: the `principal` team.
  These files define the checks, so they are the one place an agent could switch the gate off.
  Approvals are dismissed when new commits are pushed. Dependency changes are not owned: dependency
  review, the OpenSSF Scorecard and the AI review cover them.
- All review conversations, including the AI review's, must be resolved.
- History stays linear: squash or rebase merges only.
- Every required check (section 2) must pass. Where the **merge queue** is on, "Merge when ready"
  adds the pull request to the queue, which tests it on top of the latest default branch and
  merges it (squash): nobody has to update branches by hand. On the queue's test commits only
  build-test and lint run again; the checks of the pull request's own diff, and its AI review
  result, carry over. Elsewhere the branch must be up to date with the default branch.
- CodeQL must report no high or critical security alerts and no errors.
- Release tags (`v*`) cannot be moved or deleted.
- A pull request's branch is deleted automatically once it merges (it can be restored from the
  pull request page).

**Bypass:** only organization admins, only through a pull request, and only in an emergency. Each
use is visible in the repository's rule insights. Nobody else, including teams and apps, may bypass.

## 2. Required checks

Each repository carries three small caller workflows, managed by the enforcer:

| Check | What it does |
|---|---|
| `policy / build-test` | Builds and tests: Go (`go build`, `go test -race`), Python (`uv` or `pip`, `pytest`), Node (`npm test`, `tsc`). Repositories without tests at least compile. |
| `policy / lint` | Bug-class lint: `ruff` (syntax errors, undefined names), `go vet`, `staticcheck`. |
| `policy / vuln` | Dependency review: blocks new dependencies with high or critical CVEs, or with a licence outside the allow-list in [`policy.yml`](.github/workflows/policy.yml) (permissive and weak copyleft; GPL, AGPL and SSPL are not on it), and shows each new dependency's OpenSSF Scorecard. Always accepted: Google's `golang.org/x` modules (BSD-3-Clause plus the Go patent grant). Per-repository exceptions are in `enforcer/config.json`. `govulncheck` for Go. |
| `policy / secrets` | `gitleaks` on the pull request's commits. |
| `policy / workflow-security` | `actionlint` and `zizmor` on changed workflows and actions. |
| `gate / pr-hygiene` | At most 1,000 changed lines (lockfiles and generated code excluded); code changes must come with test changes. |
| `agentduet/ai-review` | Gemini review of the diff, a minute or so after the other checks. Posts inline comments; **fails on medium, high and critical findings**, except AI-artifact findings ("X doesn't exist"), which are always low: the model's knowledge of libraries and models is out of date. |

A repository's own checks (for example `DCO`, or its own test matrix) stay required as well.

## 3. AI review

- Runs on every non-draft pull request, including those from forks, and again on each push.
  Dependabot's pull requests are skipped (version bumps that dependency review, the Scorecard and
  the tests cover; Dependabot runs cannot read the key). Comments repeat only for new findings.
- Looks for bugs, security and privacy problems, concurrency issues, error handling, breaking API
  changes, suspicious dependencies, and **AI-agent artifacts**: calls to APIs that don't exist,
  placeholder logic, tests that assert nothing, and changes unrelated to the pull request.
- Repository maintainers can add guidance in `.github/ai-review.md` on the default branch.
- It runs after the other checks, as a separate workflow from the default branch, and reports
  the commit status `agentduet/ai-review`.
- It never runs the pull request's code and has no tools: it reads the diff through the API and
  posts comments.
- **A blocking finding is when people are involved:** the author fixes it, or explains why it is
  wrong and tags `@AgentDuet/ai-review-admins` on the pull request. An org admin reviews it and
  applies `ai-review-override` if it is a false positive. Low findings are comments only, but every thread still needs an answer and resolving.
- **Cost:** no limit in the workflow. Gemini spend is capped by the budget on the Google Cloud
  project that owns the key; when the budget stops the key, the status errors and pull requests
  wait until it is raised.

## 4. Overrides

Overrides are labels, and they count only when a person with **admin** role on the repository
applied them: in practice the `principal` team (org leads). Labels added by bots, AI agents, or
people with maintain or write access (including `agentduet-dev`) are ignored.

| Label | Effect |
|---|---|
| `ai-review-override` | Accepts the AI review's blocking findings (false positives). |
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
- **Credentials files are blocked:** adding or changing a `.env` file (templates such as
  `.env.example` are fine), a key store (`.key`, `.p12`, `.pfx`, `.jks`, `.keystore`), an SSH
  private key, a credentials or secrets config file, `.netrc`, `.pypirc` or `.git-credentials`
  is a blocking AI review finding whatever it contains, and so is a private key in any file.
- **Personal data:** no customer data, call recordings, transcripts or phone numbers in
  repositories, test fixtures, logs or issues. Use synthetic data.
- **Workflows:** default token permissions are read-only; each job asks for what it needs.
  Pull request code runs only on `pull_request`, with a read-only token and no secrets. The AI
  review needs the Gemini key, so it runs afterwards on `workflow_run` from the default branch,
  and never checks out or runs pull request code. `pull_request_target` is not used (GitHub blocks
  it in public repositories by default).
  Only GitHub-owned, verified-creator and explicitly allowed actions can run. Workflows from an
  outside contributor's pull request need a maintainer's approval before they run, every time
  (since 2026-12-05). Fork code doesn't run in CI, or spend the AI review's quota, until a
  maintainer has looked at it; B3Networks' open-source release procedure requires this for every
  public repository. Self-hosted runners are disabled.
- **Changes to workflows:** a pull request's own workflows run on `pull_request`, so a change
  under `.github/` could weaken or imitate a check before anyone reviews it. That is why
  `.github/` needs a code owner's approval: read workflow changes line by line before approving.
- **Dependencies:** every new dependency is named in the pull request description with the
  reason it's needed. Dependabot keeps dependencies and action versions current, waiting 7 days
  after a release before proposing it.
- **Vulnerabilities:** reported privately, as each repository's `SECURITY.md` describes.

## 6. Working with AI coding agents

- The person who opens a pull request is accountable for every line in it, whoever or whatever
  wrote it. Nobody else reads it before it merges unless the AI review blocks it: read the whole
  diff yourself first.
- Say in the pull request when an AI agent wrote the change, and which one.
- Keep pull requests small and focused on one change. Agents drift; small diffs make that visible.
- Behaviour changes need tests that would fail without the change.
- Agents must not change `.github/`, CI or dependency files to get a check to pass. Fix the cause.
- Answer every AI review comment: fix it, or reply with why it doesn't apply, then resolve it.
- Commits carry a DCO sign-off (`git commit -s`).

## 7. New and newly public repositories

The org admin who makes a repository public runs the enforcer for it the same day
([README](README.md#running-the-enforcer)). It enables Actions (in the org and in the repository),
the AI review key and private vulnerability reporting, attaches the org security configuration,
applies the rulesets, and opens a pull request adding the policy workflows, `CODEOWNERS` and
`dependabot.yml`. Once that pull request is merged, the admin runs it again: the policy checks and
the merge queue become required. If a step is missed, the daily drift report (the issue **Policy
drift report** in this repository) shows it the next day.

## Open items

- **Pin actions to commit SHAs.** Workflows still reference actions by tag. Once every
  repository's workflows are pinned, enable "Require actions to be pinned to a full-length commit
  SHA" for the organization and remove the `unpinned-uses` exception in [`zizmor.yml`](zizmor.yml).
