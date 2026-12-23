---
description: Phase 4 — review of the local diff (code + security + requirements), with up to 2 fix rounds
argument-hint: <project> [--base <branch>] [focus]
---
Request: **$ARGUMENTS**. Start by reading only `projects/<project>/STATE.md`.

1. `python studio.py diff <project> [--base ...]` (material in `review/diff_<branch>/`), `python studio.py c qa <project> --stage all`
   and `python studio.py trace <project>`.
2. In PARALLEL (one message): `code-reviewer` and `security-reviewer` with the material, the round number, the project
   language and the user's focus. A text/config-only change with no code → only the code-reviewer.
   When both finish, append `round_<N>_security.md` as is to `round_<N>.md` (it already starts with "## Security"). If
   it has a blocker and the report's verdict is not REJECTED, change the verdict to REJECTED.
3. "blocker" items: fix the small ones yourself (a few edits in one area); group the rest by owner and call each owner
   once (in parallel). Run QA again; round 2 only on what changed. At most 2 rounds.
4. Leftover "major"/"minor" items → pending list in STATE.md (per owner) and the user's questions. Findings QA did
   not catch → `python studio.py retro add ... --origin reviewer`.
5. Show the user the verdict and the summary table (blockers fixed, reservations open).

**Closeout** (before updating STATE.md): `python studio.py qa <project> --stage all` (0 errors, or each one in `qa.json` with a reason)
and `python studio.py retro closeout <project> --phase 4 --rounds R` — copy the trend and the proposals into STATE.md.
**When the phase ends**: update `projects/<project>/STATE.md` (current phase, completed phases, next action with the exact command, pending items per owner agent, decisions, questions) and tell the user, literally and in the studio language:
"run /usage, tell me the value (I'll record it) and then /clear before /continue <project>"
(pt-BR: "rode /usage, me diga o valor (eu anoto) e depois /clear antes de /continue <projeto>").
You do not run /usage or /clear: you only ask; when the user gives the value, record it in the "Usage per phase" table.
