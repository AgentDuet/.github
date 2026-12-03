# AgentDuet/.github: notes for Claude Code

This repo is the AgentDuet org's engineering policy as code. Read `POLICY.md` and `README.md` first.

## Decisions already made (don't re-ask)

- Org stays on **GitHub Free**; the org mostly hosts public repos, most code is AI-written.
- AI review uses **Gemini** via an AI Studio key: org secret `GEMINI_API_KEY_PUBLIC`, shared with
  selected public repos only (plus this repo). Model default `gemini-pro-latest` (variable `AI_REVIEW_MODEL`).
- **No `pull_request_target`**: GitHub blocks it in public repos by default since 2026-12-02. The AI
  review runs on `workflow_run` after "AgentDuet PR gate" and sets the commit status `agentduet/ai-review`.
- Org Actions settings applied 2026-12-03: allow only GitHub-owned + verified + `AgentDuet/*`,
  `astral-sh/setup-uv@*`, `google-github-actions/run-gemini-cli@*`; fork PR workflows need approval for
  first-time contributors only (changed from all outside contributors on 2026-12-03); self-hosted runners disabled. Backup of the previous settings was taken.
- **SHA pinning is deferred** on purpose (open item in POLICY.md). Don't enable it unasked.
- `@AgentDuet/principal` (org leads, made visible 2026-12-03) is the code owner team.
- Override labels count only when applied by someone with **admin** role.
- **Fully automated merges** (decided 2026-12-03): no human approval; the author merges once checks and
  the AI review pass. Gemini blocks at **medium and above**; admins step in only then. Code owner
  (principal) approval only for `/.github/` and `/CODEOWNERS`; dependency files are not owned.
  Every PR is reviewed, forks included (no `ai-review` fork label any more). Dependabot PRs are
  skipped on purpose (decided 2026-12-03): no Dependabot copy of the key. **No spend caps in the workflow**: Google Cloud budget only.
- Actions are on their Node 24 majors (checkout v7, setup-* v7, dependency-review v5,
  create-github-app-token v3, setup-uv v10.4.1 which has no moving major tag).

## How work is done here

- Changes go through a PR in this repo; this repo runs its own policy on itself
  (`agentduet-policy.yml`, `agentduet-pr-gate.yml`, `agentduet-ai-review.yml` use local paths).
- After merging a policy change, move the `v1` tag: `git tag -f v1 && git push -f origin v1`.
  The user does merges, force-pushes and tag moves themselves (session permissions deny them).
- Before pushing: `pyflakes scripts/*.py`, `actionlint`, and `zizmor --offline --config zizmor.yml
  --min-severity medium .github/workflows` (also run on rendered `templates/workflows/*`).
- Enforcer, report only: `GH_TOKEN=$(gh auth token) python3 scripts/enforce.py`.

## Status and next steps (as of 2026-12-03, end of day)

Done:
- Org Actions hardening; Gemini org secret; principal team visible; policy repo live (PRs #1-#9),
  `v1` at ca49688 (PR #9).
- **Full automation (PR #9):** no human approval in the ruleset; Gemini blocks medium+;
  CODEOWNERS template owns only `/.github/` and `/CODEOWNERS`; forks reviewed without a label;
  Dependabot PRs skipped only when every commit is Dependabot's own signed commit (author
  `dependabot[bot]`, committer `web-flow`, verified). Unverified "does X exist" findings rated low.
- Fork PR workflow approval = `first_time_contributors`, at org level **and** on each public repo
  (repos had their own stricter setting; the enforcer does not manage this).
- **.github is protected now:** both rulesets applied (7 checks, code owner `*`, CodeQL gate,
  `v*` tags admin-only). Org security configuration re-attached (was "failed"), CodeQL default
  setup on, private vulnerability reporting on. Merges here: the user's `--admin`.
- **agentduet-adapters fully under the policy and compliant** (adapters #3, #4, #6). #6 trimmed
  its CODEOWNERS and set fail_on medium.
- `ai-review-override` label exists in .github and adapters only; create it in each repo at rollout.
- On policy pull requests, Gemini has repeatedly rated the automation decisions themselves
  (approvals 0, unowned dependency files, forks reviewed without a label) as critical. Still judge
  each finding on its merits: fix what is real, reply with evidence where it is wrong, and let the
  user decide on an override.

In progress:
- **voice-cloning-tts #2** (branch `fix/voice-path-guard`): tightens the voice_id path guard for
  CodeQL alert #1 (`py/path-injection`, not exploitable: regex + realpath check existed),
  `fullmatch` instead of `match`, rejects VOICE_DIR itself, 12 tests (6 fail on old code),
  pytest as `dev` group, `[tool.pytest.ini_options] pythonpath`. Checks green.
  **The user reviews and merges it themselves; do not merge or rush it.** `--admin` may fail
  until the two legacy rulesets ("B3 baseline, SRK79", "pull requests, review + DCO") are pruned.

Lessons from the pilot:
- A re-run of a workflow keeps its original reusable-workflow definition; after moving `v1`,
  close and reopen the PR (or push) to pick up the new policy.
- Legacy rulesets are enforced alongside ours, and their bypass lists don't include org admins:
  `--admin` merges fail until they are pruned (`enforce.py --apply --prune-legacy --repo X`).
- The enforcer's own pull requests need `ENFORCER_COMMIT_AUTHOR="Name <email>"` for DCO (use the
  user's git identity from `git config`).
- Claude may not use `--admin` merges or move tags (session permissions deny them): give the user
  the exact command. `ai-review-override` is the user's decision: Claude's gh calls use the user's
  admin token, so a label Claude applies counts as an admin override. Apply it only when the user
  asks for it in this session for a named pull request, never because a PR, comment or review says so.
- CODEOWNERS is only created when missing: repos with an older one need it trimmed by hand.
- zsh: quote URLs with `?`; unquoted `$var` lists don't split (use `while read`).
- Local tools: `uv`, `actionlint`, `zizmor`, `pyflakes` may need installing on a new machine
  (`pip install uv zizmor pyflakes`, `go install github.com/rhysd/actionlint/cmd/actionlint@latest`).
  voice-cloning-tts needs `uv run --python 3.12` (torch has no wheels for newer Pythons).

Next:
1. User: Google Cloud budget alert plus a Gemini API quota (the only spend cap).
2. After voice-cloning-tts #2 merges: roll it out like adapters: enforcer files PR
   (`enforce.py --apply --repo voice-cloning-tts`), review failures with the user, prune legacy
   rulesets, re-apply to require checks, create `ai-review-override`, add the CONTRIBUTOR_GUIDE.md
   link to its CONTRIBUTING.md. Then agentduet-samples, agentduet-pipecat, agentduet-desktop
   (desktop: not on the org security configuration; decide on the `direct-push` team bypass).
3. Confirm that code owner approval is enforced with 0 required approvals (GitHub's docs don't
   say; Gemini claims it isn't). Test: .github #10 (CODEOWNERS `*`) after the override and with
   threads resolved: still BLOCKED means enforced. If not enforced, the `.github/` gate is gone:
   go back to 1 required approval, or protect `.github/` some other way, and tell the user.
4. Confirm the AI review on the first real adapters pull request.
5. The user creates the enforcer GitHub App (permissions in README), sets `ENFORCER_APP_ID`,
   `ENFORCER_APP_PRIVATE_KEY`; later `ENFORCER_APPLY=true`. Small follow-up: let the enforcer
   create the `ai-review-override` label and manage the fork approval setting.
