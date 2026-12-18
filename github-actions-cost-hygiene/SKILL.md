---
name: github-actions-cost-hygiene
description: >-
  Use when you own or change a GitHub repo's Actions workflows, or when Actions
  minutes or spend look high: cheap triggers, concurrency, small matrices,
  caching, timeouts and a monthly audit. Generic; works in Cursor and Claude Code.
metadata:
  pattern: pipeline
  version: "1.1.0"
---
# GitHub Actions cost hygiene

For every bot or agent that owns a repo. Keep it generic: no repo names, tokens or secrets in workflows you write from this.

## 1. Know the bill
- Private repos draw on the account's included minutes (Free 2,000 min/month, Pro 3,000 min/month). Public repos on standard GitHub-hosted runners are free.
- Making a repo public makes standard runner minutes free, but visibility is the owner's product call. Never change a repo's visibility yourself.
- Each job is rounded up to a whole minute, so a 3-second job bills 1 minute.
- Runner multipliers: Linux 1x, Windows 2x, macOS 10x. Use Linux unless the job truly needs another OS.

## 2. Triggers
- `push`: build only on the default branch (`branches: [main]`). Keep `pull_request` for review builds.
- Skip draft PRs (list `ready_for_review` in `types`, or CI won't start when a draft is marked ready):
  ```yaml
  on:
    pull_request:
      types: [opened, synchronize, reopened, ready_for_review]
  jobs:
    build:
      if: github.event.pull_request.draft == false
  ```
- Where agents push many commits to one PR, keep the PR a draft while iterating so the draft filter skips CI. Run the full suite locally or in a sandbox first, then mark the PR ready once.
- Use `paths` / `paths-ignore` so docs-only or notes-only changes (`**/*.md`, `docs/**`) don't build, and give each check only the files it covers (for example a frontend lint runs on `web/**` only). In a monorepo, don't run the whole app test suite when a PR touches only model or other non-code files; give that suite a `paths` filter for the code it tests.

## 3. Concurrency
Cancel superseded runs on the same branch or PR. This covers `push` runs on the default branch too, not only PR runs:
```yaml
concurrency:
  group: ${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true
```

## 4. Matrices and heavy suites
- On PRs, run quick checks and one runtime version (the one production uses).
- Run the full matrix and any heavy runtime suite on the default branch (`push` to main) or on a nightly `schedule`.

## 5. Caching and timeouts
- Turn on dependency caching (`actions/setup-node` with `cache: npm|pnpm|yarn`, `actions/setup-python` with `cache: pip`, or `actions/cache`).
- Set `timeout-minutes` on every job (for example 10 to 15), so a hung job can't burn the 6-hour default.

## 6. Fewer, bigger workflows
Merge many tiny workflows that each run for seconds into one workflow with one job and several steps. Ten 3-second jobs bill 10 minutes; one job with ten steps bills 1.

## 7. Failing workflows
Fix or disable an always-failing workflow quickly (`gh workflow disable <name>`, or remove its trigger). Red runs on every push cost minutes and hide real failures.

## 8. Required checks versus skipped runs
If a required status check would block a PR that `paths` or the draft filter skipped, either add a lightweight always-run job with the same check name that passes when nothing relevant changed, or adjust the branch protection rule. Never leave PRs stuck on "Expected — waiting for status".

## 9. Monthly audit
- When billing scopes are available, read the account's Actions usage from `/users/<u>/settings/billing/usage?year=Y&month=M`. The older `/users/<u>/settings/billing/actions` now returns 410.
- Group `usageItems` by `repositoryName` to find the top spender. Compare `netAmount` with `grossAmount`: while the included quota lasts, net stays at 0; once net rises above 0, the quota has run out.
- When they are missing, estimate from run timings: list the month's workflow runs and their jobs, round each job's duration up to whole minutes, apply the OS multiplier, and rank workflows by minutes.
- Fix the top spenders with rules 2 to 7, and note the result where your team keeps working notes.
- For the top spender, a self-hosted runner on the owner's own machine is an option. Setting one up is a deploy, so propose it and wait for the owner's yes.

## Releases

A merge is not a release: never let a workflow or a bot tag, publish a release or upload a package just because a PR merged. Release workflows run on a tag or a manual dispatch the owner asked for, never on push to the default branch. See the skill merge-is-not-release.

## Checklist for a new or changed workflow
- [ ] `push` limited to the default branch; `pull_request` skips drafts
- [ ] `paths` / `paths-ignore` set
- [ ] concurrency group with cancel-in-progress
- [ ] small PR matrix and quick checks on PRs; full matrix and heavy suites on main or nightly
- [ ] heavy app suite gated by `paths` in a monorepo
- [ ] caching and `timeout-minutes`
- [ ] Linux runner unless needed
- [ ] required checks still report on skipped PRs

## History
- 1.1.0 (2026-12-18): usage billing endpoint and net-vs-gross check in the monthly audit; draft PRs while agents iterate; heavy suites off PRs; `paths` for model-only PRs in a monorepo; concurrency on main runs; self-hosted runner and repo visibility are owner calls.
