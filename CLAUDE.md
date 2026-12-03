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
  all outside contributors; self-hosted runners disabled. Backup of the previous settings was taken.
- **SHA pinning is deferred** on purpose (open item in POLICY.md). Don't enable it unasked.
- `@AgentDuet/principal` (org leads, made visible 2026-12-03) is the code owner team.
- Override labels count only when applied by someone with **admin** role.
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

## Status and next steps (as of 2026-12-03)

Done: org Actions hardening; Gemini org secret; principal team visible; policy repo live with
PRs #1-#3 merged and `v1` at the current main; end-to-end run (all 7 checks + Gemini review) green.

1. Pilot: `enforce.py --apply --repo agentduet-adapters` (needs `gh auth refresh -s workflow`).
   Opens a PR adding the 3 policy workflows, CODEOWNERS, dependabot.yml; adds the two rulesets.
   Existing rulesets stay until `--prune-legacy` is approved.
2. Create the enforcer GitHub App (permissions in README), set `ENFORCER_APP_ID`,
   `ENFORCER_APP_PRIVATE_KEY`; later `ENFORCER_APPLY=true`.
3. Roll out to the other public repos; then decide on pruning legacy rulesets and bypasses
   (`direct-push` team on agentduet-desktop).
4. Separate: high-severity CodeQL alert `py/path-injection` in `voice-cloning-tts/server.py`.
