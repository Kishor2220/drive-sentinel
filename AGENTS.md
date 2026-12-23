# Drive Sentinel contributor guide

Read [the project handoff](docs/PROJECT_HANDOFF.md) first. It records the agreed goal, two-camera setup, current verification status, code map and acceptance criteria. It is written for someone with no previous chat history.

## Before working

- Check the current task, branch, working tree and commit. For Plan B, compare with [PR #1](https://github.com/Kishor2220/drive-sentinel/pull/1) and its current checks. If the PR has moved or closed, establish the current source of truth before editing. Preserve unrelated work.
- The classroom scope is frozen. Prioritize reproducible bugs, reliability, tests and helping the examiner run the existing demo. Confirm any scope change with the project owner.
- Treat the handoff's CI snapshot as history. Check the current code and run results before repeating work. Older roadmap and release files describe earlier builds.

## When changing code

- Keep the examiner in control. Unclear seat, image loss or stale identity must stay visible as uncertainty. Keep simulated inputs labelled. Never infer a verdict from hand count, a zone entry or a pedal event.
- Reproduce the problem with synthetic inputs, add a failing regression test, make the smallest justified fix and run the relevant checks in the handoff. Preserve test strength. Report failures and skips.
- Keep credentials, camera URLs, models, signing material, participant information, recordings, reports and private worksheets outside tracked files. Use disposable data for automated checks.
- Follow the current user's authorization for writes. For PR work, verify the repository, branch and expected head before pushing. Do not force push. No merge, deployment, workflow or permission change is part of the classroom handoff.
- The existing Plan B webhook uses `[Plan B repair]` for its own repair commits. When handling a webhook for such a commit, verify only. Do not start a second repair loop.

## Leave a usable handoff

When scope, setup, verification or the next task changes, update the relevant section of [PROJECT_HANDOFF.md](docs/PROJECT_HANDOFF.md). Record the tested commit, checks, skips, evidence links and remaining work. Distinguish software results from observed physical trials. Keep the summary short and use plain English. Kannada is useful for the project owner.
