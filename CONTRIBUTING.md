# Contributing

Thank you for helping. This is the default guide for AgentDuet repositories; a repository's own
`CONTRIBUTING.md` takes precedence. **Start with the five-minute
[contributor guide](https://github.com/AgentDuet/.github/blob/main/CONTRIBUTOR_GUIDE.md)**: what
every pull request needs, how it gets merged, and how to fix each check. The full rules are in the
[AgentDuet engineering policy](https://github.com/AgentDuet/.github/blob/main/POLICY.md).

## Making a change

1. Fork the repository and create a branch for your change.
2. Keep one change per pull request, and say in the description what it fixes and how you tested it.
3. Add or update tests for any change in behaviour. Run the tests before you push.
4. Name any new dependency in the description, with the reason it is needed.
5. Open a pull request. Automated checks run on it, including an AI review, and a maintainer
   reviews it. All checks must pass and review conversations be resolved before it is merged.

On pull requests from forks, an org lead starts the AI review after reading the diff, so expect
the `agentduet/ai-review` status to wait for that.

## Using AI coding tools

You're welcome to use them. You are responsible for every line you submit: read and understand
it before opening the pull request, and say in the description which parts an AI tool wrote.

## Sign off every commit

Every commit must carry a sign-off stating that you have the right to submit it under the
project's licence: the [Developer Certificate of Origin](https://developercertificate.org).

```
git commit -s -m "Fix the folder picker"
```

To add a missing sign-off to the last commit: `git commit --amend -s --no-edit`, then
`git push --force-with-lease`. For several commits: `git rebase --signoff HEAD~3`.

## Reporting a vulnerability

Please do not open a public issue for a security problem. See [SECURITY.md](SECURITY.md).
