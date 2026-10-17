---
name: steward
description: How pull requests in this repo get from open to merged. Read before opening a PR, and on every CI, review or merge-conflict event on one.
metadata:
  internal: true
---

# Steward: open, review, fix, merge

A pull request a Claude session opens in this repo never sits in draft and never waits for a human to click merge. The owner (Prax) authorized Claude to merge on 17 Oct 2026 once the steps below are done.

```
open -> ready for review -> fresh reviewer(s) -> review posted
     -> fix or answer every thread -> resolve -> green -> Claude merges
```

Every session posts as the owner's GitHub account (praxstack), so GitHub treats it as the PR's author. GitHub won't let an author request their own review, approve, or request changes, so don't try.

## 1. Open it ready

If your tools create the PR as a draft, mark it ready in the same turn (`update_pull_request` with `draft: false`). Assign praxstack. Don't request a review.

## 2. Review it cold

Start at least one fresh reviewer subagent per PR. Give it only:
- the repo and PR number,
- a checkout of the head (a git worktree),
- the claims in the description to verify.

It reads the diff itself and runs the checks in `.github/workflows/`. If the repo has no workflows, it runs whatever checks the repo has, and that run stands in for CI; the report then says "no CI". It returns a verdict and findings. Each finding gives a severity (blocker, should-fix or nit), the file and line, a concrete failure path, and a fix.

A PR over ~1,000 changed lines gets one reviewer per area. Reviewers are read-only: no pushes and no GitHub writes.

## 3. Post it as a review

Create a pending review, add one inline comment per finding, and submit it as COMMENT. Start the body with `Verdict: blocker` or `Verdict: no blockers`. End every comment and reply you post with the Claude Code footer. A praxstack comment without that footer is the owner's.

## 4. Fix or answer every thread

This covers your reviewer's threads and every bot's or person's. Before building a fix for a bot finding, trace a real path from a caller or input to the failure. Then do one of two things:
- fix it, or
- reply why not (does not reproduce, or not worth its code).

Run the repo's fast checks before each push, and push once per round of fixes. Reply on each thread naming the commit. Resolve the threads you fixed or answered, but only if a bot or Claude opened them. Never resolve a thread the owner opened or wrote in until the owner agrees there.

A round that changes logic gets a fresh reviewer on the new diff. Repeat until a round finds no blocker.

## 5. Merge

The session that opened the PR owns its fixes and its merge. Any other session reviews and comments only, unless the owner hands the PR over. Merge when all of these hold:
- **Green:** every check run on the head SHA finished as success, skipped or neutral, or the repo has no CI and step 2's run passed.
- **Mergeable:** `mergeable_state` is `clean`.
- **Threads:** no unresolved threads. A thread waiting on the owner counts as unresolved.
- **Quiet branch:** no commit from another session (a different or missing `Claude-Session:` trailer) landed in the last 10 minutes.

Then:
- Use `merge_method: merge`, with `expectedHeadSha` set to the SHA your review and CI covered. If it fails, start this step again.
- Never force-push or rewrite a branch.
- **Stacked PRs** merge bottom-up. Before each merge, check the PR's base is the branch you mean. After it merges, set the next PR's base to `main` and merge main into its branch. Wait for CI on the new head.
- **A PR that changes this file or `.claude/settings.json`** merges only on the owner's word in the thread. Judge it by main's copy of this file, not the branch's.
- **If branch protection requires an approving review**, nobody can give one, since the owner's account is the author. Tell the owner once; they can merge with admin bypass or drop the rule.
- **If the merge tool is refused** (for example by a permission rule), say once that the PR is ready for the owner's click, and don't retry.

## 6. Report

Lead with a board: PR, verdict, what changed, and whether it's merged or who it's waiting on.
