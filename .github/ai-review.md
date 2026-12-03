# AI review guidance for AgentDuet/.github

This repository holds the org's policy workflows and scripts. When reviewing it, pay particular attention to:

- Anything in `pr-gate.yml` or the scripts it runs that could check out, import or execute code from the
  pull request being reviewed (these run with a write token and the Gemini key).
- Shell injection through `${{ }}` expressions in `run:` steps; untrusted values must go through `env:`.
- Ways a pull request author, bot or write-only collaborator could get an override label accepted.
- Data sent to the Gemini API: secrets or sensitive files must be filtered or masked first.
- Changes to rulesets or the enforcer that would weaken protection on any repository.
