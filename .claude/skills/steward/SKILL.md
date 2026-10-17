---
name: steward
description: How pull requests in this repo get from open to merged. Read before opening a PR, and on every CI, review or merge-conflict event on one.
metadata:
  internal: true
---

# Steward: open, review, fix, merge

A pull request in this repo never sits in draft and never waits for a human to click merge. The owner (Prax) authorized Claude to merge on 17 Oct 2026 once the steps below are done.

```
open -> ready for review -> fresh reviewer(s) -> GitHub review posted
     -> fix or answer every thread -> resolve threads -> CI green -> Claude merges
```

## 1. Open it ready

If your tools create the PR as a draft, mark it ready for review in the same turn (`update_pull_request` with `draft: false`). Assign the owner and request their review.

## 2. Review it cold

Start at least one fresh reviewer subagent per PR. Give it only the repo, the PR number, a checkout of the head (a git worktree), and the claims in the description to verify. It reads the diff itself, runs the checks CI runs (see `.github/workflows/`), and returns a verdict plus findings: severity (blocker, should-fix, nit), file and line, a concrete failure path, and a fix. A PR over ~1,000 changed lines gets one reviewer per area. Reviewers are read-only: no pushes, no GitHub writes.

## 3. Post it as a real review

Create a pending review, add one inline comment per finding, and submit it as COMMENT, or REQUEST_CHANGES when there is a blocker. Never APPROVE your own PR as a stand-in for a human.

## 4. Fix or answer every thread

This covers your reviewer's threads and every bot's or person's. Before building a fix for a bot finding, trace a real path from a caller or input to the failure. Then either fix it, or reply why not (does not reproduce, not worth its code). Run the repo's fast checks before pushing, push once, reply on each thread naming the commit, and resolve the threads you fixed. A fix that changes logic gets a second fresh reviewer on the new diff.

## 5. Merge

Merge when all of these hold: CI green on the head commit, no unresolved threads, mergeable, and any required approval present.

- A thread waiting on an owner decision counts as unresolved. Ask the owner, and don't merge over it.
- Stacked PRs merge bottom-up. After each merge, bring the base into the next PR and let CI rerun.
- If another session pushed to the branch in the last few minutes (see the `Claude-Session:` trailer on recent commits), wait for it to settle before you merge.
- If branch protection needs a human approval, ask the owner for that one click.

## 6. Report

Lead with a board: PR, verdict, what changed, merged or waiting on whom.
