# Contributing to AgentDuet public repositories

A five-minute read for anyone opening a pull request in an AgentDuet public repository, whether
you write the code yourself or with an AI agent. The full rules are in [POLICY.md](POLICY.md).

## Before you open a pull request

- [ ] **One change per pull request**, under **1,000 changed lines** (lockfiles and generated code don't count).
- [ ] **Tests** added or updated for any change in behaviour.
- [ ] **Every commit signed off:** `git commit -s`.
- [ ] **No secrets, keys, customer data, call recordings, transcripts or phone numbers** anywhere in the diff.
- [ ] **New dependencies** named in the description, with why you need them.
- [ ] **AI-written code disclosed** in the description, and every line read and understood by you.
- [ ] The repository's tests pass locally.

## How your pull request gets merged

1. You open the pull request. The checks run (about 5 minutes); the AI review follows a minute later.
2. Fix what fails. Answer every AI review comment (fix it, or reply why it doesn't apply) and resolve it.
3. Once every check is green and every conversation is resolved, **you merge it**: click **Merge
   when ready**, and the merge queue tests it on the latest `main` and merges it (no need to update
   your branch). No human approval is needed. From a fork, a maintainer clicks it for you.

People get involved only when:
- the AI review blocks it: fix the findings, or tag `@AgentDuet/ai-review-admins` on the pull
  request to review a false positive;
- it changes `.github/` or `CODEOWNERS`: the `@AgentDuet/principal` team must approve
  (pushing again dismisses that approval).

## The checks, and how to fix them

| Check | Fails when | Reproduce or fix locally |
|---|---|---|
| `policy / build-test` | The build or tests fail in a clean environment (no API keys, no local files) | `pytest` / `uv run pytest`, `go test -race ./...`, `npm test`. Tests must not need real credentials or network. |
| `policy / lint` | Syntax errors, undefined names, `go vet` or `staticcheck` findings | `ruff check --isolated --select E9,F63,F7,F82 .` · `go vet ./...` · `staticcheck ./...` |
| `policy / vuln` | A **new** dependency has a high or critical CVE, or Go code reaches a known vulnerability | Pick a fixed version. `govulncheck ./...` |
| `policy / secrets` | A commit in the pull request contains something that looks like a secret | Remove it from **history** (rewrite the commit, don't just delete the line) and **rotate the secret**. |
| `policy / workflow-security` | A changed workflow has an injection risk or a broken expression | `actionlint` and `zizmor` on the file. Pass untrusted values through `env:`, never `${{ }}` inside `run:`. |
| `gate / pr-hygiene` | Over 1,000 changed lines, or code changed without test changes | Split the pull request, or add tests. |
| `agentduet/ai-review` | The AI review found a **medium, high or critical** issue | See below. |
| `DCO` | A commit has no sign-off | `git commit --amend -s --no-edit` (or `git rebase --signoff main`), then `git push --force-with-lease`. |
| `CodeQL` | A new high or critical security alert | Open the alert from the check and fix the code it points to. |

## The AI review

- It reviews the diff for bugs, security and privacy problems, concurrency, error handling and
  typical AI-agent mistakes (invented APIs, empty tests, unrelated changes).
- **Medium, high and critical** findings fail the check. AI-artifact findings (an API, model or
  package that "doesn't exist") never do: they are always rated low. Low findings don't, but every comment
  still needs an answer before merging: fix it, or reply with why it doesn't apply and resolve the thread.
- Every pull request is reviewed, including those from forks. Dependabot's are skipped.
- **It can be wrong**, especially about recent tool versions. If a blocking finding is a false
  positive:
  1. Reply to the finding and explain why it is wrong.
  2. In a comment on the pull request, tag `@AgentDuet/ai-review-admins`. The tag reaches every
     org admin, so do not ask one admin by name or in chat.
  3. The first admin who checks the finding applies the `ai-review-override` label, or replies
     with the reason for a refusal.
- Maintainers can give it repository-specific guidance in `.github/ai-review.md`.

## Working with AI coding agents

- **You are accountable for every line**, whoever wrote it. Read the whole diff before asking for review.
- Keep agents on one task. Reject unrelated edits, invented APIs, and tests that assert nothing.
- **Nobody reads your pull request before it merges** unless the AI review blocks it. Your read
  of the diff is the human review.
- **Never change `.github/`, CI or dependency files to make a check pass.** Fix the cause.
  `.github/` needs a code owner's approval for exactly this reason.
- Never paste secrets, customer data or private code into prompts.

## Security and privacy

- **Leaked a secret?** Rotate it first, then remove it, then tell the principal team. Push protection
  blocks most known key formats, but not all.
- **What leaves GitHub:** the AI review sends the pull request's title, description and diff to Google's
  Gemini API. Lockfiles, generated code and files that may hold secrets (`.env*`, keys, certificates,
  credential files) are never sent, and values that look like tokens are masked first.
- Use synthetic data in tests, fixtures, logs and issues.
- **Report vulnerabilities privately** (Security tab › Report a vulnerability, or the address in
  `SECURITY.md`), never in a public issue.

## Labels only admins can apply

They count only when an org admin applies them; from anyone else, including bots, they are ignored.

| Label | Use |
|---|---|
| `ai-review-override` | Accept the AI review's blocking findings (false positives) |
| `large-pr` | Accept a pull request over 1,000 lines |
| `no-tests-needed` | Accept a code change without test changes |

## Contributing from a fork

Each pull request from a fork waits for a maintainer to approve its workflows before the checks
and the AI review run. Once approved, it's checked and reviewed like everyone else's.

## Questions

Ask in the pull request, or contact the `@AgentDuet/principal` team.
