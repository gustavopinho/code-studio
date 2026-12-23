---
description: Phase 3 — implements a batch of plan tasks, in parallel by owner, with tests and QA
argument-hint: <project> [T-01,T-02 | batch N]
---
Request: **$ARGUMENTS**. Start by reading only `projects/<project>/STATE.md` and `python studio.py map <project> --sections git,stack,plan,qa`.

1. Check you are on the agreed branch (`git -C <repo> branch --show-current`); if not, ask before switching.
   A dirty tree with changes that are not part of this work → ask before going on.
2. Pick the tasks: those in the arguments or the next pending batch of the plan.
3. Order: `data-specialist` first if there is a schema change; then the remaining owners IN PARALLEL (one message with
   all of them), each with all its tasks of the batch, the cited requirements/ACs and the retro lessons.
   The `test-specialist` joins in (tests cite the requirement ID).
4. After the batch: `python studio.py c qa <project> --stage all`. Fix small errors yourself; the rest go back to the owner (grouped, one call per
   owner, in parallel). X01 (missing tool) → tell the user the stack's "install" command; do not invent a result.
5. Show `git -C <repo> diff --stat` and propose ONE commit per task in the repo's pattern
   (`feat(scope): summary — FR-NNN`). Commit only with the user's "ok"; never push without an explicit request.
6. `python studio.py trace <project>` and update the plan/STATE.md (remaining batches = next action).

**Closeout** (before updating STATE.md): `python studio.py qa <project> --stage all` (0 errors, or each one in `qa.json` with a reason)
and `python studio.py retro closeout <project> --phase 3 --rounds R` — copy the trend and the proposals into STATE.md.
**When the phase ends**: update `projects/<project>/STATE.md` (current phase, completed phases, next action with the exact command, pending items per owner agent, decisions, questions) and tell the user, literally and in the studio language:
"run /usage, tell me the value (I'll record it) and then /clear before /continue <project>"
(pt-BR: "rode /usage, me diga o valor (eu anoto) e depois /clear antes de /continue <projeto>").
You do not run /usage or /clear: you only ask; when the user gives the value, record it in the "Usage per phase" table.
