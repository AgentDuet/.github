# AgentDuet/.github

The AgentDuet organization's engineering policy, as code. **Read [POLICY.md](POLICY.md) first.**
Contributors: start with the five-minute [CONTRIBUTOR_GUIDE.md](CONTRIBUTOR_GUIDE.md).

| Path | What it is |
|---|---|
| [`POLICY.md`](POLICY.md) | The rules every public repository follows |
| [`CONTRIBUTOR_GUIDE.md`](CONTRIBUTOR_GUIDE.md) | What contributors need to know, in five minutes |
| [`.github/workflows/policy.yml`](.github/workflows/policy.yml) | Reusable workflow: build-test, lint, vuln, secrets, workflow-security |
| [`.github/workflows/pr-gate.yml`](.github/workflows/pr-gate.yml) | Reusable workflow: PR hygiene (`pull_request`) |
| [`.github/workflows/ai-review.yml`](.github/workflows/ai-review.yml) | Reusable workflow: AI review with Gemini (`workflow_run` after the PR gate); sets the `agentduet/ai-review` status |
| [`.github/workflows/enforcer.yml`](.github/workflows/enforcer.yml) | Daily job that applies the policy to every public repository |
| [`scripts/`](scripts) | The scripts those workflows run (Python standard library only) |
| [`rulesets/`](rulesets) | Branch and tag rulesets the enforcer applies |
| [`enforcer/config.json`](enforcer/config.json) | Per-repository settings: extra required checks, test requirement, AI-review threshold |
| [`templates/`](templates) | Files the enforcer adds to each repository |
| `SECURITY.md`, `CONTRIBUTING.md`, `.github/pull_request_template.md` | Defaults for every repository that has none of its own |
| `LICENSE`, `NOTICE` | Apache-2.0; copyright B3Networks Pte Ltd |

## Releasing a policy change

Repositories call the workflows at `@v1` and run the scripts at `v1`. A pull request here is
checked with its own version of the policy workflow. After merging, move the tag:

```
git tag -f v1 && git push -f origin v1
```

Breaking changes (new required inputs, renamed checks) go out as `v2`: update `policy_ref` in
`enforcer/config.json`, and the enforcer opens pull requests moving each repository over.

## Running the enforcer

Locally, with an org owner's token (`gh auth refresh -s admin:org` first):

```
GH_TOKEN=$(gh auth token) python3 scripts/enforce.py              # report only
ENFORCER_COMMIT_AUTHOR="$(git config user.name) <$(git config user.email)>" \
  GH_TOKEN=$(gh auth token) python3 scripts/enforce.py --apply --repo agentduet-adapters
```

In Actions it uses a GitHub App owned by the org, with these permissions:

- Repository: Administration (read and write), Contents (read and write), Pull requests (read
  and write), Workflows (read and write), Metadata (read)
- Organization: Administration (read and write), Secrets (read and write)

Install it on all repositories, then set the variable `ENFORCER_APP_ID` and the secret
`ENFORCER_APP_PRIVATE_KEY` in this repository. Scheduled runs report only until the variable
`ENFORCER_APPLY` is set to `true`.

## Settings

| Where | Name | Purpose |
|---|---|---|
| Org secret | `GEMINI_API_KEY_PUBLIC` | Gemini API key for public repositories (AI Studio, billing enabled) |
| Org or repo variable | `AI_REVIEW_MODEL` | Gemini model; default `gemini-pro-latest` |
| This repo, variable | `ENFORCER_APP_ID` | Enforcer app ID |
| This repo, secret | `ENFORCER_APP_PRIVATE_KEY` | Enforcer app private key |
| This repo, variable | `ENFORCER_APPLY` | `true` lets scheduled runs fix drift |
