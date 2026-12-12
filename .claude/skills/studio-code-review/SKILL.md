---
name: studio-code-review
description: How to review code in code-studio — material (local diff or GitHub/Azure DevOps/GitLab PR), checking order, severities, report format and security checklist. Use when reviewing a diff or a PR, or when fixing review findings.
---
# Code review — quick reference

Full checklist: `docs/REVIEW.md`. Report in the project language.

- Material: `python studio.py diff <p>` (branch + uncommitted against the base) or `python studio.py pr <p> <n> --worktree`
  → `review/<diff_branch|pr_n>/meta.md`, `files.md` (file, +/-, owner), `diff.patch`.
- Numbers before opinion: `python studio.py qa <p> --stage all [--worktree pr-<n>]`, `python studio.py trace <p>`.
- Order: requirements/ACs → correctness → security → design/repo patterns → performance → tests → maintenance.
- Severity: **blocker** (bug, security flaw, AC not met, broken contract, data loss, failing test),
  **major** (real risk, debt that will cost, missing test for an AC), **minor** (style, naming), **praise**.
- Each item: `file:line`, what happens × what should happen (cite the AC/requirement), concrete suggestion, owner.
- Verdict: APPROVED · APPROVED WITH RESERVATIONS · REJECTED (n blockers). At most 2 rounds per phase.
- Post on the PR: `python studio.py comment <p> <n> <file.md>` — only with the user's "ok". Never approve/merge.
