---
description: Reviews a GitHub, Azure DevOps or GitLab Pull Request (code, security, requirements) and, if the user wants, posts the report on the PR
argument-hint: <project> <PR number> [--platform github|azure|gitlab] [focus]
---
Request: **$ARGUMENTS**. Standalone review: it does not change the project's phase. If the repo has no project in the
studio yet, create one just for review: `python studio.py new <name> --repo <path>` (ask for the path if missing).

1. `python studio.py pr <project> <n> --worktree` → `review/pr_<n>/` (meta.md, files.md, diff.patch) and a working copy
   of the PR in `output/worktrees/pr-<n>` (it does not touch the user's branch).
2. `python studio.py c qa <project> --worktree pr-<n> --stage static,lint,types,tests,build` (dependencies not installed
   in the worktree → X01: give the "install" command and go on with the static stage only; do not install without asking).
3. Requirements: tickets cited in the description/commits (e.g. PROJ-123, AB#4521, #12) → `python studio.py import <project> ...`
   so the reviewer can check the acceptance criteria; if the project has a `requirements.md`, use it too.
4. In PARALLEL, in the project language: `code-reviewer` (writes `review/pr_<n>/review.md`) and `security-reviewer` (writes
   `review/pr_<n>/security.md`). When both finish, append the second as is to `review.md` (it already starts with
   "## Security"). If it has a blocker and the report's verdict is not REJECTED, change the verdict to REJECTED.
5. Show the user the verdict and the blockers. Ask whether to post it: `python studio.py comment <project> <n>
   review/pr_<n>/review.md` (settings asks for confirmation). Never approve/merge the PR.
6. Items QA did not catch → `python studio.py retro add --origin reviewer ...`. At the end: `python studio.py clean <project>`
   if the user will not review again.
