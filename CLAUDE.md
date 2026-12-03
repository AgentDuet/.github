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

## Status and next steps (as of 2026-12-03)

Done:
- Org Actions hardening; Gemini org secret; principal team visible; policy repo live (PRs #1-#7),
  `v1` moved after each merge.
- **agentduet-adapters is fully under the policy**: policy workflows, CODEOWNERS and dependabot.yml
  merged (adapters #3); legacy rulesets pruned; all 7 policy checks plus `agentduet/ai-review` and
  `DCO` required on main. Its Gemini tests were fixed to run without an API key (adapters #4).

Lessons from the pilot:
- A re-run of a workflow keeps its original reusable-workflow definition; after moving `v1`,
  close and reopen the PR (or push) to pick up the new policy.
- Legacy rulesets are enforced alongside ours, and their bypass lists don't include org admins:
  `--admin` merges fail until they are pruned (`enforce.py --apply --prune-legacy --repo X`).
- The enforcer's own pull requests need `ENFORCER_COMMIT_AUTHOR="Name <email>"` for DCO.
- Claude may not use `--admin` merges (session permissions deny it). This repo still needs a principal
  approval on every PR (its CODEOWNERS is `*`), so the user merges here.
- CODEOWNERS is only created when missing: repos rolled out earlier (adapters) keep the old
  dependency-file entries until they are edited by hand.

Next:
1. Roll out one repo at a time, same steps as adapters: files PR, review failures with the user,
   fix real issues, merge, prune legacy rulesets, re-apply to require checks. Order:
   voice-cloning-tts, agentduet-samples, agentduet-pipecat, agentduet-desktop
   (desktop: not on the org security configuration; decide on the `direct-push` team bypass).
   In each, add a one-line link to CONTRIBUTOR_GUIDE.md in the repo's own CONTRIBUTING.md: all
   five have one, so the org default CONTRIBUTING.md is never shown (the org PR template is).
2. Confirm the AI review on the first real adapters pull request (none yet).
3. The user creates the enforcer GitHub App (permissions in README), sets `ENFORCER_APP_ID`,
   `ENFORCER_APP_PRIVATE_KEY`; later `ENFORCER_APPLY=true`.
4. Separate: high-severity CodeQL alert `py/path-injection` in `voice-cloning-tts/server.py`; the
   CodeQL gate will block PRs touching that code once voice-cloning-tts is enforced.
